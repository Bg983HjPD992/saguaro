# REPORT-ds4-qfn-ideas — which recent QFN/Qwen4 speedups carry over to the DeepSeek-V4.1 Flash engine (src/ds4)

STUDY (off-card), per PLAN-ds4-qfn-ideas.md. No code changes, no GPU, no tests run (the plan names none and forbids
code changes). Inputs read: `./ref/PERF-LEDGER.md`, `./ref/DESIGN-per-arch-kernels.md`, the QFN engine
(`engines/qfn/`), the DS4 engine (`src/ds4/`), `serve/`, `CMakeLists.txt`, `CHANGELOG.md`.

## 0. The DS4.1F profile that decides every ranking

DS4.1 Flash is a ~300 GB model, mostly in RAM. On our hardware the decode is **CPU-lane + PCIe bound**, not GPU-bound:
most routed experts run on the host CPU lane (AVX rows) or are streamed over PCIe into a small VRAM ring; the GPUs compute
the VRAM-resident part and the attention/dense. `DESIGN-per-arch-kernels.md:58-59` states it: *"its decode is mostly
CPU-lane/PCIe-bound on our hardware, so its first lever is the CPU rows per ISA (AVX1 / AVX2 / AVX-512 VNNI), then VRAM
residency."* Single RX 9070 XT (16 GB, 96 GB RAM, Zen 5 AVX-512) and 2x P40 users stream experts from RAM/NVMe too.

Consequences for this study:

- **GPU expert-kernel rewrites are low-yield for DS4 decode** (the cards are not the bottleneck) but **not useless for
  reads** (prompt expert GEMMs + attention are GPU-bound) or for the single-card configs where more experts fit in VRAM.
- **Anything that cuts CPU-lane misses or PCIe traffic is the high-yield class** (decode is bound there).
- DS4 is **already strong** where QFN also invests: per-ISA CPU rows, an INT8 tensor-core indexer, expert prefetch
  (lookahead + idle-link ring), an O_DIRECT RAM expert store, a heavily-tuned read pipeline, and a server-level loop guard.
  Several plan candidates are therefore "present already" or "not applicable".
- DS4 is **missing** a few QFN mechanisms outright: the per-arch defaults tables, the turn-save/write-behind session
  layer, and the three MTP/DSpark window ideas (batched draft passes, lookup-drafter-skip, zero-copy combine).

## 1. Ranked table

Status: **MISSING** = not in DS4, portable from QFN. **PRESENT** = DS4 already has it (or an equivalent).
**N/A** = not applicable to DS4's model/kernels. Gain class: decode tok/s and read tok/s.
"Exact" = output bits unchanged; "rounding" = summation/placement-order change only (the DS4 placement class, KL ~ floor).
Hardware columns: **T4x4** (the EP box, `SAGUARO_DS4_EP`), **9070XT** (1x RX 9070 XT, 96 GB RAM, Zen 5), **2xP40** (sm_61).

| # | candidate (plan item) | QFN source | DS4 status | T4x4 | 9070XT | 2xP40 | exact? | effort |
|---|---|---|---|---|---|---|---|---|
| 1 | **Expert prefetch — add the recent-pick signal** (refines DS4's existing guess) | `engines/qfn/src/core/qfn_prefetch.cpp:39-50` | PRESENT infra, MISSING the recent-pick signal | **decode +** (fewer CPU-lane misses; DS4_PREFETCH serves 25-28 % today) | decode + (same) | decode + (same) | rounding (placement: expert moves CPU-lane↔VRAM) | med |
| 2 | **Per-arch defaults tables** (sm_61 / sm_75 / gfx12 switch tables) | `engines/qfn/src/core/nv_defaults.cpp`, `arch_defaults.cpp` | **MISSING** (DS4 has only 3 ad-hoc `env_default`s, `src/ds4/ds4_main.cpp:5238-5257`) | enabler (tuning without config edits) | enabler (gfx12) | enabler (sm_61) | exact (config only) | med |
| 3 | **Zero-copy combine** (combine reads CPU-miss rows in place) | `engines/qfn/src/core/verify.cpp:454-462`; CHANGELOG `:143-144` (+0.6 % 4xT4, +1.1 % 9070XT, byte-identical) | **MISSING** (DS4 combine is a different shape, `src/ds4/ds4_model.cu:8317-8319`; DS4 has `DS4_STREAM_ZC` for streaming) | decode + (small) | decode + | decode + | exact (0-ULP upstream) | med-high (DS4 shape differs) |
| 4 | **Lookup-drafter-skip** (skip a neural draft when prompt-lookup holds a reliable match) | CHANGELOG `:30-36` (`SAGUARO_SFX_SKIP`, Basalt #2403; unmeasured) | **MISSING** (DS4 has DSpark + prompt lookup, `src/ds4/ds4_model.cu:1681`) | decode + on lookup-friendly text | decode + | decode + | exact (same drafts kept) | high (DSpark is block/markov) |
| 5 | **Turn-save handover + session-save delay** (write-behind, delta, non-blocking saves) | `engines/qfn/src/core/session_dir.cpp:143-147,480-482,573-624,894-911` | **MISSING** (DS4 keeps state in slots/restore-points + serve layer) | TTFT + (resume/switch) | TTFT + | TTFT + | exact | med (DS4 persistence differs) |
| 6 | **Batched MTP draft passes** (draft all slots' windows in passes) | `engines/qfn/src/core/mtp_pass.cpp:1-13`; CHANGELOG `:141-142` (+0.2 % 9070XT) | **MISSING** | multi-chat decode + (small; CPU-bound caps it) | + | + | exact | med |
| 7 | **CPU expert rows per ISA** (AVX2/AVX-512/VNNI on Zen; AVX1 on Xeon) | `engines/qfn/src/kernels/cpu/expert.cpp` (`s2_expert_vnni`) | **PRESENT — DS4 ahead** (`src/ds4/ds4_iq_cpu.cpp:41,70-116` avx1/avx2/x512/w512/pop512/bmi2; `src/ds4/ds4_gguf_cpu.cpp:217-279` MX VNNI tiers + measured tier pick) | already shipped (ledger 11-23: ours beats upstream PR #1204, up to +30 % IQ3_S) | x512/w512 tiers cover Zen 5 AVX-512 | avx1/avx2 tiers | exact (tiers same bits) | — |
| 8 | **Read pipeline** (chunk size, CPU-lane overlap) | QFN `--prefill-pipe`, chunk 8192 | **PRESENT — DS4 tuned** (chunk 8192 pinned; `DS4_READ_HELP`, `SAGUARO_DS4_READER`, `SAGUARO_DS4_READ_GROUP`, `DS4_LEND_SHADOW`/`DS4_PIN_OVERLAP`; ledger: 8192 best, 4096/16384 worse) | reads (already optimized) | reads | reads | exact | — |
| 9 | **sm_75 INT8 mma for verify windows** | QFN MMQ int8 mma m8n8k16 (`verify_kernels.cu`) | **PRESENT (indexer) / N/A (experts)** — DS4 indexer already on INT8 TC (`src/ds4/ds4_kernels.cu:1311-1449,4752-4759`, `DS4_INDEX_TC`, shipped 11-11); DS4 routed experts are i-quants (codebook), not int8, so int8-mma expert GEMM does not apply; dense/attention already on TC | indexer done | indexer done | indexer done | — | — |
| 10 | **Engram residency / table placement** | (no QFN Engram; nearest = MiniMax elastic index keys) | **PRESENT — DS4-only feature** (`src/ds4/ds4_engram_io.hpp`: EgRowCache clock-eviction, EgReader threaded + optional unbuffered, `DS4_EG_LATE`); ledger 11-15: Engram O_DIRECT **CLOSED** (buffered reads no waste on x86, O_DIRECT slower; waits only 0.1-3 % of a long read) | small (ceiling 0.1-3 %) | small | small | exact | — |
| 11 | **loop-guard** | `serve/loop_guard.py:3` ("works on the token ids ... so every engine") | **PRESENT** (server-level, engine-agnostic; ledger confirms DS4 uses it) | n/a (quality, not speed) | n/a | n/a | exact | — |
| 12 | **Staged / decode-once expert kernels** (KQ_SPLIT / EXPERT_V2K / Q8ROWS1 family) | `engines/qfn/src/core/nv_defaults.cpp:49-52` | **N/A for routed experts / PARTIAL** — DS4 routed experts are i-quants decoded by `ds4_iq.cu` "light" kernels that already read each weight once for <=16-row experts (`src/ds4/ds4_gguf.cu:2156`); the K-quant staged family targets Q4_K/Q5_K/Q8_0, not DS4's IQ2/IQ3 experts | small (CPU-bound decode) | small | small | exact | — |
| 13 | **Issue #16 sm_61 grouped kernel** (`s2_expert_grouped.cu`) | `src/kernels/cuda/s2_expert_grouped.cu` (in `maya_kernels`, `CMakeLists.txt:763`; QFN sm_61 tuning, `DESIGN-per-arch-kernels.md:48-50`) | **N/A** — DS4 links `maya_kernels` (`CMakeLists.txt:1076`) but never calls it; the grouped kernel is a K-quant (Q4_K) decode tuning, DS4's experts are i-quants | — | — | — | — | — |

**Read of the table.** The two highest-yield, lowest-risk carries are **#1 (recent-pick prefetch)** and **#2 (per-arch
defaults tables)**. #1 attacks DS4's actual bottleneck (CPU-lane misses) on machinery that already ships, and QFN's own
code says DS4's current guess is the weak point. #2 is the explicitly-requested enabler (`DESIGN-per-arch-kernels.md:58-59`)
for the P40 (sm_61) and 9070 XT (gfx12) configs DS4 has no tuning table for today. #3-#6 are real but carry more
uncertainty (DS4's combine/draft/session shapes differ from QFN's) or smaller caps. #7-#13 are present, tuned, or not
applicable — DS4 is already at or ahead of QFN on the CPU-rows, read-pipeline, indexer-TC, Engram and loop-guard items.

## 2. Implementation briefs (top 5)

### Brief 1 — Recent-pick prefetch signal for DS4's expert guess  (rank #1)

**Why.** DS4 prefetches experts two ways today: a lookahead guess (`DS4_AHEAD`: while layer L runs, the device guesses the
next layer's picks from L's router gate and `os::prefetch`es them from the files, `src/ds4/ds4_model.cu:2265-2275`) and the
idle-link ring (`DS4_PREFETCH`, shipped 11-13: guessed CPU-lane experts staged over idle PCIe into a 16-slot VRAM ring so
the GPU computes them instead of spinning on the CPU lane; serves ~25-28 % of CPU-lane misses, ledger `:581-589`). Both
guesses are **router-gate based** and, per QFN's own comment, *"DS4's guesses are wrong by a whole window too"*
(`engines/qfn/src/core/qfn_prefetch.cpp:40`). QFN adds a stronger, complementary signal: **the conversation's own recent
picks, newest first** ("a pick one token old is this conversation's expert", `qfn_prefetch.cpp:39-41`), then profile heat
for what has not been routed lately (`qfn_prefetch.cpp:44-50`, `list_locked`).

**What to change (files).**
- `src/ds4/ds4_model.cu` — where `route_pair` / the `DS4_AHEAD` guess is produced (~`:2265-2275`, `:1844-1853`), add a
  per-conversation recent-pick ring (the last W picks per layer, newest first) and consult it before the gate guess when
  ordering the prefetch/ring copies. The host-side bookkeeping mirrors `engines/qfn/src/core/qfn_prefetch.cpp`
  (`record` / `list_locked`): stamp each pick with the window id, list recent-first then heat.
- `src/ds4/ds4_store.hpp` — the `--ssd-cache` store already queues "demand vs guess" reads with a lookahead
  (`ds4_store.hpp:14-16`); feed it the recent-pick-ordered guess list so a guessed read that becomes demand is dropped/
  re-ordered correctly.
- Switch name: `SAGUARO_DS4_PREFETCH_RECENT` (0 = today's gate-only guess; N = how many recent picks per layer to keep,
  e.g. 8). Follow the `DS4_PREFETCH` naming and the `env_count`/`getenv` pattern at `src/ds4/ds4_main.cpp:5238`.

**Expected gain.** Decode (the CPU-lane-bound metric). Better guess recall moves more CPU-lane misses onto the GPU ring /
pre-fetches them from NVMe before they are asked. DS4_PREFETCH serves 25-28 % today; a recent-pick signal that beats the
gate guess (QFN rates it the strongest) should push that up on conversation-heavy decode. Reads: indirect (the store's
guess queue warms sooner). On 9070XT/2xP40 (more experts offloaded to RAM/NVMe) the NVMe-readahead half helps more.

**Exactness.** Rounding (placement) class, not exact: when a guessed expert is computed on the GPU ring instead of the CPU
lane, the sum order changes (the DS4 placement effect). DS4_PREFETCH already ships at this class (decode KL 0.0082 vs
floor 0.0074, ledger `:586`). No routing change — the same experts are computed, only fetched/computed earlier or on a
different lane. Judge with the DS4 placement reference (a placement-change reference build), per the ledger's evict3 note.

**Test.** CPU-only: extend `tests/ds4_store_test.cpp` (the store runs over a file of fake experts) with a recent-pick
ordering case. Card (manager): the `DS4_PREFETCH` gate shape (bench/ds4-pf2, 4 loads/arm) crossed with
`SAGUARO_DS4_PREFETCH_RECENT` off/on — solo / n2 / 57K read / beside, plus decode KL vs a placement-change reference.

---

### Brief 2 — Per-arch defaults tables for DS4  (rank #2)

**Why.** QFN applies a per-architecture table of exact speed switches at startup
(`engines/qfn/src/core/nv_defaults.cpp:18-89` for sm_86/sm_75/sm_60/sm_61, `arch_defaults.cpp:12-77` for gfx1151/gfx12),
each member measured on that arch, each droppable with `NAME=0`, the user's setting always winning
(`nv_defaults.cpp:91-100`). DS4 has **no** such table — only three ad-hoc `env_default`s
(`src/ds4/ds4_main.cpp:5238-5257`: `CUDA_MODULE_LOADING`, `DS4_MODULE_WARM`, `DS4_XFER_WAIT1`). `DESIGN-per-arch-
kernels.md:58-59` (item 8) explicitly asks for the per-arch rules on DS4's GPU kernels, and the P40 (sm_61) and 9070 XT
(gfx12) configs are exactly where DS4 has no tuned switch set today.

**What to change (files).**
- New `src/ds4/ds4_arch_defaults.cpp` (+ `.hpp`) mirroring `nv_defaults.cpp`'s shape: a `ds4_default_env(major, minor)`
  (CUDA) / `ds4_default_env(gcn_arch)` (HIP) returning `{switch, value}` pairs, applied with the user-wins rule
  (`setenv(..., 0)`), one `SAGUARO_DS4_<ARCH>_DEFAULTS=0` off-switch per arch, and the same startup log line.
- Seed it from DS4's existing per-arch switches. Candidates already in the tree: the INT8-TC indexer
  (`SAGUARO_DS4_INDEX_TC`, `src/ds4/ds4_kernels.cu:4752-4759` — already on by default on gfx11, opt-in elsewhere), the
  sparse-attention FP16 TC path, `DS4_ROUTE_FUSE` (`:1844`), `DS4_INDEX_TC_SM75` (`:4754`). The sm_61 (P40) and gfx12
  (9070 XT) rows get DS4's measured-exact members; sm_75 (T4) gets the EP box's tuned set.
- Call it from `ds4_main.cpp` start (next to the existing `env_default` block, `:5238`), after device detection.

**Expected gain.** No direct speed change by itself (it is a mechanism) — but it is the enabler for per-arch tuning of DS4
on P40/gfx12 without per-box config edits, and it surfaces which DS4 switches are arch-specific (the audit
`DESIGN-per-arch-kernels.md:46-57` calls for). It also gives the manager one place to turn a whole arch's set off
(`SAGUARO_DS4_SM61_DEFAULTS=0`) for a regression check.

**Exactness.** Exact — it only sets environment defaults; the user's setting wins; no kernel or numerics change.

**Test.** CPU-only: a `ds4_arch_defaults_test` mirroring `engines/qfn/src/core/nv_defaults_test.cpp` /
`arch_defaults_test.cpp` (table contents per arch, user-wins, off-switch). Card (manager): one combined load per arch we
own (sm_61 P40, sm_75 T4, gfx12 9070 XT) as a regression check, per `DESIGN-per-arch-kernels.md:4-5`.

---

### Brief 3 — Zero-copy combine for DS4's expert sum  (rank #3)

**Why.** QFN's `SAGUARO_ZERO_COPY_COMBINE` (Strata #9539 combine half, `engines/qfn/src/core/verify.cpp:454-462`) makes
the combine kernel read the CPU's missed rows straight from the pinned `m_ymiss_` block and the GPU's hit rows from
`hit_out`, removing the `copy_rows_from_mapped` launch and the `parts_out` VRAM round-trips. Measured +1.1 % decode on an
RX 9070 XT, +0.6 % on 4x T4, within noise on a P40, **byte-identical on all three** (CHANGELOG `:143-144`). DS4's combine
is `moe_combine` / `moe_combine_rows` (`src/ds4/ds4_model.cu:8317-8319`), summing the VRAM experts' weighted outputs; the
CPU-lane's weighted part arrives separately over PCIe (`rp.cpu[t]`, `:18004-18044`). DS4 already has a zero-copy
*streaming* path (`DS4_STREAM_ZC`, `:2384`) and a zero-copy all-reduce grid cap (`SAGUARO_DS4_AR_ZC_BLOCKS`), but the
combine itself is not zero-copy.

**What to change (files).**
- `src/ds4/ds4_model.cu` (~`:8317`) and `src/ds4/ds4_kernels.cu` (`moe_combine`): inspect whether the CPU-lane part or the
  expert outputs make a host↔device round-trip (a mapped copy or a `parts_out`-style buffer) that the combine could read
  in place. DS4's CPU part is host-computed and sent in the response, so the transferable piece is likely the
  **VRAM-expert output** side (avoid a VRAM round-trip if one exists) — this needs the code read the study could not
  finish off-card.
- Switch name: `SAGUARO_DS4_ZERO_COPY_COMBINE` (default off until the card A/B), mirroring QFN's opt-in.

**Expected gain.** Decode, byte-identical class. QFN's +0.6 % on 4x T4 is the realistic T4x4 expectation; the 9070 XT
(+1.1 %) is the upside. On 2x P40 QFN saw noise, so expect ~0 there.

**Exactness.** Exact (0-ULP upstream; byte-identical on three archs). This is the cleanest quality story of the top items.

**Test.** CPU-only: none obvious (kernel-level). Card (manager): decode A/B off/on (solo / n2 / beside) with a
byte-identity check (greedy answers), per the QFN measurement shape. **Caveat:** the study could not confirm DS4 has the
round-trip QFN removes — the first step is the code read; if DS4's combine is already in-place, this drops to "present".

---

### Brief 4 — Lookup-drafter-skip for DS4's DSpark  (rank #4)

**Why.** QFN's `SAGUARO_SFX_SKIP=1` (Basalt #2403, CHANGELOG `:30-36`): when the prompt-lookup drafter holds a long
reliable match (match floor, the window's own room, trust at `lookup_rate >= 0.90`), the batch pump replaces the next
neural draft launch with the lookup's proposal — the plan follows the text while drafts are not ready, the skipped
round's lesson is taken at the verdict. It cuts neural-draft compute on lookup-friendly text (tool calls, code, repeated
context). DS4 has both halves — a DSpark neural drafter and prompt lookup (`Options::lookup`, `src/ds4/ds4_model.cu:1681`)
— but no skip: DS4 always runs the DSpark block drafts.

**What to change (files).**
- `src/ds4/ds4_model.cu` (the DSpark draft/verify path, ~`:1681`, `:571-630`): where a round's drafts are drawn, add a
  lookup-match check that can substitute the lookup proposal for the DSpark block draft when the match clears the floor.
  DS4's DSpark is block-based with a markov head (`:739-740`, `dspark_markov_rank`), so the substitution point and the
  "lesson at the verdict" need DS4's draft chain, not QFN's per-slot MTP.
- Switch name: `SAGUARO_DS4_SFX_SKIP` (default off; QFN's is unmeasured on card too, CHANGELOG `:35-36`).

**Expected gain.** Decode on lookup-friendly text (agentic/tool/code). QFN's gain is **not yet measured** (the four-arm
card A/B is pending, CHANGELOG `:35`), so expect uncertain; the win is fewer draft launches where lookup already knows the
answer. On a CPU-bound decode the draft compute is a smaller share than on QFN, so the cap is lower.

**Exactness.** Exact (the same drafts are kept; a skipped round's proposal is the lookup's, which the verify then judges —
"the tokens verify keeps" do not change, `:1490`).

**Test.** CPU-only: a draft-plan unit test (which round skips, the floor, the trust gate) mirroring QFN's
`mtp_pass_rows_test.cpp` shape. Card (manager): the four-arm A/B (skip off/on x passes off/on), greedy answers
byte-equal, decode not slower. **Highest effort / most uncertain of the top 5** — ranked #4 for that reason.

---

### Brief 5 — Turn-save handover + session-save delay for DS4  (rank #5)

**Why.** QFN's `SessionDir` persists a conversation per turn in the background: state captured from its sources, written
behind a delay (`SAGUARO_TURN_SAVE_DELAY_S`, `engines/qfn/src/core/session_dir.cpp:143-147,480-482`), later turns writing
only the delta (`write_turn`, `:573-624`), and a handover that lands a due save when its place is taken
(`:894-911`), with a reclaim path under pressure (`session_save_reclaim.hpp`). The point is TTFT: a save never blocks the
serve thread, and a resumed conversation reads back a small delta instead of re-reading. DS4 persists conversation state
differently — engine slots (`SAGUARO_DS4_SLOT_KEEP`, displaced conversations set aside whole), restore-points / keep-points
(`src/ds4/ds4_serve_wire.hpp:11-17`), and the serve layer's save/restore (`POST /slots/<id>?action=save|restore`,
CHANGELOG `:135-137`) — so there is no engine-side write-behind turn-save with a delay.

**What to change (files).**
- This is the least direct carry: DS4's persistence is slot/serve-layer based, not a QFN-style `SessionDir`. The
  transferable pieces are (a) the **write-behind delay** (a save is due after a delay, a not-yet-due one does not hold the
  writer, `session_dir.cpp:480-482`) and (b) the **delta turn save** (later turns write only what changed,
  `:633-706`), if DS4's save path writes whole states synchronously anywhere on a TTFT-critical path.
- First step: a code read of the DS4 serve-layer save path (`serve/server.py`, `serve/turn_record.py`) and
  `ds4_serve_wire.hpp` to find whether any save blocks TTFT. If DS4's saves are already non-blocking (slot keep, background),
  this drops to "present".
- Switch name (if built): `SAGUARO_DS4_TURN_SAVE_DELAY_S`, mirroring QFN's.

**Expected gain.** TTFT on conversation resume / switch / re-admit after eviction — not decode or read throughput. For a
300 GB model mostly in RAM, conversations largely live in RAM slots, so the disk-save TTFT may be a small share; the value
is on the re-admit-after-eviction and restart-recovery paths.

**Exactness.** Exact (same bytes saved; the delay/delta change when and how much is written, not what).

**Test.** CPU-only: mirror `engines/qfn/src/core/turn_save_test.cpp` / `session_save_reclaim_test.cpp` for DS4's save path.
Card (manager): resume TTFT (A resumes after B), restore-exact check (the ledger's `restore_exact.py` shape).
**Ranked #5** because it is a TTFT feature on a differently-shaped DS4 persistence path, with the throughput impact
uncertain and a code-read prerequisite.

## 3. Present / not-applicable detail (the lower rows)

- **#7 CPU expert rows per ISA — PRESENT, DS4 ahead.** DS4 detects and tiers the CPU at runtime:
  `src/ds4/ds4_iq_cpu.cpp:70-116` (`iq_isa`: avx1, avx2, x512 = AVX-512 F/BW/VL/DQ+BMI2, w512, pop512 = VPOPCNTDQ, bmi2;
  the AVX1 rows in `iq_avx1_kern.inc` for the Sandy/Ivy Bridge Xeons) and `src/ds4/ds4_gguf_cpu.cpp:217-279` (the MX/MXFP8
  path's vnni256 / vnni512 / vbmi tiers with a **measured** runtime tier pick, `measure_tier`/`pick_tier`,
  `SAGUARO_DS4_MX_TIER`). Ledger 11-23 (`:890-892`): DS4's AVX1 rows beat upstream PR #1204 at every type/token count
  (up to +30 % on IQ3_S); the scale-table idea was taken (+2.5 % GSQ decode, bit-exact). The plan's "VNNI on Zen" is
  covered for the MX path; for the IQ routed experts VNNI (int8 `dpbusd`) does not accelerate the 2-3-bit codebook/grid
  decode, which is why the IQ rows have no VNNI tier — that is correct, not a gap. Zen 5's AVX-512 is covered by the
  x512/w512 tiers. **No carry needed; DS4 is the reference here.**
- **#8 Read pipeline — PRESENT, DS4 tuned.** Chunk 8192 pinned (ledger `:206-207`: 8192 chosen over 4096; 16384 worse,
  buffers cost ~190 cached experts/card). DS4's read overlap machinery is extensive and shipped: `DS4_READ_HELP`
  (helper cards compute streamed experts during reads, ledger `:249`), `SAGUARO_DS4_READER` (background reader,
  `:563-569`), `SAGUARO_DS4_READ_GROUP` (layer-major chunk groups, `src/ds4/ds4_model.cu:924-928`), `DS4_LEND_SHADOW` +
  `DS4_PIN_OVERLAP` (ledger `:253`). The plan's "CPU-lane overlap" during reads: DS4 reads stream experts into VRAM and
  compute them on the GPU (with helpers), the CPU lane being the decode's; the overlap DS4 does is GPU↔GPU (read help) and
  read↔answer (reader). **No carry; already at the tuned point.**
- **#9 sm_75 INT8 mma verify windows — PRESENT (indexer) / N/A (experts).** DS4's indexer scores on INT8 tensor cores
  (`index_score_tc_kernel`, `mma.sync m16n8k32` int8 on sm_75+, `src/ds4/ds4_kernels.cu:1311-1449`; `DS4_INDEX_TC` /
  `DS4_INDEX_TC_SM75`, `:4752-4759`; shipped 11-11, ledger `:35`). Its sparse attention is on FP16 TC (Volta/Turing,
  `:15`). DS4's **routed experts are i-quants** (IQ2_XXS/IQ2_XS/IQ3_XXS..., `src/ds4/ds4_iq.cuh:1-7`), decoded through
  codebooks, not int8 — an int8-mma expert GEMM does not apply to them. The dense matrices (Q8_0/Q6_K/FP16) are GEMV/TC
  already. **No carry.**
- **#10 Engram residency — PRESENT, DS4-only; O_DIRECT rejected.** Engram (n-gram memory, layers 1 and 14, 24 rows from
  FP8 tables, `src/ds4/ds4_model.cu:4`) has a bounded clock-eviction row cache (`EgRowCache`,
  `src/ds4/ds4_engram_io.hpp:42-44`), a threaded reader with its own handles and an optional unbuffered mode
  (`EgReader::start`, `:188-206`), and `DS4_EG_LATE` (an Engram layer waits for its own table's rows). Ledger 11-15
  (`:700-704`): Engram O_DIRECT **CLOSED off-card, not built** — buffered 4 KiB-page reads fetch ~1.03x 4 KiB per 144-byte
  row (no waste on x86), O_DIRECT 4 KiB was **slower** (~67K vs ~110K rows/s) and gives up page-cache hits; the AC922 win
  came from POWER's 64 KiB pages. Engram waits are 0.1-3 % of a long read; the cold-cache penalty ~1-2 s per 100K read is
  the ceiling for any Engram IO change. QFN has no Engram. **No carry; the IO lever is measured-closed.**
- **#11 loop-guard — PRESENT.** `serve/loop_guard.py:3`: it "works on the token ids the server reads from the engine, so
  every engine" gets it; it runs in `server.Service._sliced`. The ledger confirms DS4 uses it (`:510-512`: DS4 ends long
  answers via its loop guard even with `ignore_eos`). Engine-agnostic, server-level. **No carry.**
- **#12 staged/decode-once expert kernels — N/A for routed experts / PARTIAL.** QFN's `KQ_SPLIT` ("Q4_K / Q5_K / Q8_0
  experts decoded once per window, not once per entry"), `EXPERT_V2K` and `SM75_Q8ROWS1`
  (`engines/qfn/src/core/nv_defaults.cpp:49-52`) target K-quant types. DS4's routed experts are i-quants; its "light"
  kernels already read each weight once for the experts of <=16 rows (`src/ds4/ds4_gguf.cu:2156`, `ds4_iq.cuh:150-152`),
  and the >16-row (prompt) experts go through the tiles. The decode-once pattern is present where it applies. The staged
  family's value is a GPU-decode optimization; DS4's decode is CPU-lane bound, so even if ported it would be small.
  **No carry for the routed experts.**
- **#13 issue #16 sm_61 grouped kernel — N/A.** `src/kernels/cuda/s2_expert_grouped.cu` is in `maya_kernels`
  (`CMakeLists.txt:763`) and `maya-ds4` links `maya_kernels` (`CMakeLists.txt:1076`), but no DS4 source references it
  (grep: no `expert_grouped` / `s2_expert` in `src/ds4/`). It is a Qwen4 Q4_K grouped-decode tuning
  (`DESIGN-per-arch-kernels.md:48-50`); DS4's experts are i-quants. **No carry.**

## 4. Open questions (for the manager)

1. **Zero-copy combine (#3) prerequisite:** the study could not confirm off-card whether DS4's `moe_combine`
   (`ds4_model.cu:8317`) has a host↔device or VRAM round-trip that QFN's zero-copy combine removes. DS4's CPU-lane part is
   host-computed and arrives in the response (a different shape from QFN's pinned `m_ymiss_` batch-verify path). The first
   implementation step is that code read; if DS4's combine is already in-place, #3 drops to "present".
2. **Turn-save (#5) prerequisite:** DS4's persistence is slot/restore-point + serve-layer based, not a QFN-style
   `SessionDir`. Whether any DS4 save blocks TTFT (and so would benefit from a write-behind delay / delta) needs a read of
   the serve-layer save path (`serve/server.py`, `serve/turn_record.py`). If DS4's saves are already non-blocking, #5 drops.
3. **Per-arch table seeding (#2):** which DS4 switches are measured-exact per arch (sm_61 P40, sm_75 T4, gfx12 9070 XT) is
   a card-measurement task — the table mechanism is off-card, but its members need the manager's per-arch card loads
   (`DESIGN-per-arch-kernels.md:4-5`: one combined card load per arch we own, regression-only).
4. **Recent-pick prefetch (#1) interaction with EP:** the EP box (`SAGUARO_DS4_EP`) splits decode across partner cards;
   the recent-pick ring should be tested with EP on and off (the ledger's EP prototype is parked, `:739-744`, so EP-off is
   the live shape, but the switch should not assume EP-off).
5. **Quality bars:** any prefetch/combine change that moves an expert between CPU-lane and VRAM is placement-class
   (rounding), judged against a placement-change reference build (the ledger's evict3 / BORROW / READ_HELP floors,
   `:477-479,713-715`), not against exactness. Zero-copy combine and lookup-drafter-skip are exact/byte-identical class.
   The ratified bars (QFN top-1 >= 96.24 %, DS4 indexer int8 TC KL 0.0151, `PERF-LEDGER.md:27-31`) apply; a DS4-specific
   bar, if wanted, is Ken's call.

## 5. Run notes

- **What changed:** only this report (`REPORT-ds4-qfn-ideas.md`). No code changes (the plan forbids them).
- **Files read (evidence):** `ref/PERF-LEDGER.md`, `ref/DESIGN-per-arch-kernels.md`,
  `engines/qfn/src/core/{nv_defaults,arch_defaults,qfn_prefetch,mtp_pass,verify,session_dir}.cpp`,
  `engines/qfn/src/kernels/cpu/expert.cpp`, `src/ds4/{ds4_main,ds4_model,ds4_kernels,ds4_iq_cpu,ds4_gguf_cpu,ds4_gguf}.cu*`,
  `src/ds4/{ds4_store,ds4_engram_io,ds4_serve_wire,ds4_draft_placement,ds4_iq}.hpp*`, `serve/loop_guard.py`,
  `CMakeLists.txt`, `CHANGELOG.md`, `docs/{DIVERGENCE,INKLING2,SETTINGS}.md`.
- **Tests run:** none. The plan is a study ("No code changes. No GPU.") and names no test modules, so per the run rule
  ("run ONLY the test modules the plan names") nothing was run. No GPU, no engine, no `nvidia-smi`.
- **GPU tests owed to the manager (only if the top items are implemented):** Brief 1 — the DS4_PREFETCH gate shape crossed
  with `SAGUARO_DS4_PREFETCH_RECENT` off/on (solo/n2/57K-read/beside + decode KL vs a placement reference). Brief 2 — one
  combined card load per arch (sm_61 P40, sm_75 T4, gfx12 9070 XT), regression-only. Brief 3 — DS4 zero-copy-combine decode
  A/B with a byte-identity check. Brief 4 — the four-arm SFX_SKIP A/B (greedy byte-equal). Brief 5 — resume-TTFT +
  restore-exact. None run here (off-card study).
- **Constraints honoured:** stayed inside the worktree; relative paths only; no `cd`, no `git stash`, no sub-agents, no
  `git add -A`; scratch not needed (no temp files); committed after writing the report.