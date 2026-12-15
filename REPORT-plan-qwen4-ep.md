# REPORT-plan-qwen4-ep - expert-parallel Qwen4 (QFN engine) design, DESIGN ONLY

PLAN-plan-qwen4-ep.md carried out: the plan is a design job ("Write DESIGN-qwen4-ep.md (no code)"),
so the deliverable is one document and no code, no switch, no build and no test run. `ref/` was read
as the plan says (`ref/TOPOLOGY.md`, `ref/DESIGN-per-arch-kernels.md`); nothing outside the worktree
was read, listed or written.

## What changed

**`DESIGN-qwen4-ep.md`** (new, 779 lines) - the design, in the plan's four numbered parts:

1. **§1 - how the QFN decode step runs a layer today across the split.** The stages and what each owns
   (`GpuStage`, `SplitDrive`, `set_stage` / `set_next`), one window layer by layer (`Verifier::run`),
   who computes each routed pick (the `kind` table, and that `kind == 2` already means "the peer card
   computes it"), the cross-card hand-off and where its per-token cost is (40.0 KiB per token per
   boundary for Qwen4; P2P inside a socket pair, host memory across the QPI; serial against
   `SAGUARO_SPLIT_OVERLAP`), MTP verify windows (T 1..4 on the shipped config, the drafter bound to
   the last stage's card) and batched chats (the weights read once per window for all S rows).
2. **§2 - how DS4's EP works.** Placement (`ep_reserve`'s refusals, the pairs, the pool taken out of
   each card's own expert room; `ep_select`'s greedy pick), the exchange (the three host-mapped
   buffers, `kEpTag` on the owner's table, the partner's `helper_take` spinning on `req->seq`,
   `win_experts` writing the weighted sum into `ep_res`, `signal_seq`, the owner's `ep_add`), the
   scheduling (`ep_window` before the layers, `ep_loop` in layer order on the holder's stream,
   `ep_release` for a failed window), and the per-token cost: two host round trips per split layer per
   window and `2 * T * dim * 4` bytes of `x`.
3. **§3 - the options**, each with its per-token exchange size, sync points, P2P vs host paths on
   mangonel's topology, VRAM / expert-room effect, MTP-verify and multi-chat behaviour, and a tok/s
   estimate against the 92: (a) EP across all four, (b) pair EP like DS4, (c) TP of the attention and
   the shared parts, (d) the hybrid.
4. **§4 - the recommendation**, the switch name, what stays exact, the HIP / Metal / 2x P40
   implications, and eight implementation steps for a follow-up job. Plus **§5** (what must be
   measured first) and **§6** (six open questions).

Five commits, one per plan step plus a review pass (below).

## The answer, in short

The mechanism is half-built: the QFN engine already has a cross-card expert-compute path
(`kind == 2`, the peer tier, `engines/qfn/src/core/expert_source.cpp:5683` +
`engines/qfn/src/core/peer_experts.cpp:248`) that is **refused beside a layer split**
(`engines/qfn/src/program/generate.cpp:4469-4474`). Lifting that refusal is step 1 of the follow-up.

But the ceiling is low, for three reasons the design states up front:

- **The routed and shared experts are ~35 % of what a token reads** (§3.0, derived from the geometry
  and the pack: 2.32 GB a token, 710 MB routed + 89 MB shared). Two thirds need TP to split, and
  engines/qfn has no tensor-parallel path at all.
- **DS4's +92 % does not transfer.** DS4's EP moved work *off the CPU lane onto a GPU*, so a 320 GB/s
  read replaced an AVX row and the small exchange was free by comparison. Qwen4 on 4x T4 has every
  expert in VRAM (`docs/MODELS.md:421`) - there is no CPU lane to move off, so a Qwen4 EP moves work
  *between GPUs* and pays PCIe for it.
- **The recorded numbers cannot tell whether decode here is bandwidth-bound at all.** 92 tok/s is
  consistent with a one-token window at 213 GB/s or a three-token window at 71 GB/s; and
  `docs/BENCHMARKS.md:38`'s own "1 / 2 / 4 at once 57.2 / 58.9 / 68.7 total" hints at the second
  reading. §3.5 gives the estimates under both, and §4.1 makes the measurement the gate.

Estimates (§3.5, one chat with drafting, against today's 92): **(a) EP 4-way 116-121 (+26-31 %)**,
(b) pair EP 108-110, (c) TP dense 152-170, (d) EP + TP 267-327. **(a) is recommended; (b) is
rejected** (worse than (a) on bytes, and it duplicates the dense work on cards that self-limit at 70 W
with three of four idle today); (c)/(d) are a separate job.

Two side findings worth the manager's attention:

- **Four cards are slower than two** on this model (92 against 97.9, `CHANGELOG.md:701` against
  `docs/BENCHMARKS.md:38`). A layer split buys capacity, not bandwidth, so 2 -> 4 should be neutral.
  If that reproduces, the cheapest decode win on the box is *fewer* cards, and every option in §3.5
  has to beat it.
- **EP would balance the split for free.** `11,22,33` gives 11/11/11/7 layers, so cards 0-2 hold
  6.25 GB of experts and card 3 holds 3.98 GB - and card 3 also runs the head and the drafter. A
  static EP re-partition puts 5.69 GB on every card and costs no extra VRAM.

## Files

| file | change |
|---|---|
| `DESIGN-qwen4-ep.md` | new, 779 lines - the design |
| `REPORT-plan-qwen4-ep.md` | new - this report |

Nothing else. No file under `src/`, `engines/`, `serve/`, `tools/`, `tests/`, `docs/` or `bench/`
was touched; `git status` is clean apart from these two. `scratch/` is empty - nothing needed a
temporary file. `serve/qfn_engine.py` was not touched (the design names no server change; §4.2 of
the document originally cited a generator path that does not exist in this tree - `serve/qfn_engine.py`
says at its head "This file is the source: edit it directly" - and the review pass corrected it).

## Tests run and their results

**None, and that is the plan's shape, not an omission.** PLAN-plan-qwen4-ep.md:7 says "Write
DESIGN-qwen4-ep.md (no code)" and names no test module; the task rule is to run only the modules the
plan names, one at a time. There were none to run. No build, no compile, no engine start, no
`nvidia-smi`, no GPU of any kind - nothing was executed against a card.

What was done instead, and is the only verification this job offers:

- **Every `file:line` in the document was read, not guessed.** Each citation was checked against the
  file before it went in; five were wrong on the first pass and were corrected in the review commit
  (`geometry.hpp:44` -> `:50` for `hc = 4`, `verify.cpp:3999` -> `:4005` for the serial sync,
  `verify.cpp:3810-3818` -> `:3814-3817` for the prelaunch thread, `expert_source.cpp:5611-5614` ->
  `:5603` for the `kind` array, `ds4_model.cu:18553` -> `:18555` for `ep_watch`, plus
  `docs/MODELS.md:459-466` -> `:461-466` and `docs/TUNING.md:82` -> `:84-85`).
- **The arithmetic in §3.0 and §3.5 was checked by hand** against the geometry
  (`engines/qfn/include/strata/core/geometry.hpp:86-105`) and the pack sizes
  (`tools/qwen4/models.json`): 3 * 2048 * 512 = 3,145,728 params an expert; 40 * 256 of them =
  32.21 B; 24.72 GB * 8 / 35 B = 5.65 bpw; a 2.22 MB blob; 22.75 GB of experts; 2.32 GB a token.
  The exchange sizes follow from `hc * n_embd + n_embd + hc = 10244` floats
  (`verify.hpp:223`) and `kWin` / `kPicks` / `kRing` (`ds4_kernels.cuh:22-23,398`).
- **Two claims are marked in the document as inferences, not measurements**, and routed to §6: the
  T4's BAR1 size (§3.1, inferred from another vendor's card via `docs/SETTINGS.md:1593`) and the
  meaning of `docs/BENCHMARKS.md:38`'s concurrency row (§1.7, §6.3).

## GPU tests owed to the manager

None were run here. Everything below needs a card; all of it is listed so the manager can route it.

**From §5 of the design - the measurement that gates the whole job** (mangonel's 4x T4, the shipped
config `--layer-split 11,22,33`, UD-Q4_K_XL, clocks locked, `--spec 3 --spec-min-p 0.5`):

1. `SAGUARO_VERIFY_PROFILE=1`, one chat with drafting and 4 chats at once. Read off what share of a
   window is expert bytes, what share is attention and the head, what share is the host's waits.
   **This decides whether any of §3 is worth building** - §3.0's unknown.
2. The same with `SAGUARO_SPLIT_OVERLAP=1`, and with `SAGUARO_P2P_HANDOFF=1`, each alone. Neither has
   been measured on a T4 (`generate.cpp:12128-12130` says the first was measured on 2x RX 7900 XTX
   only).
3. The control: the same model on **two** cards of one pair, against the four-card 92.
4. The power question, free with the above: clocks and power draw with one card working against four.

**From §4.5 step 8 - the card A/B for the follow-up job** (only if step 0 says build):

5. Mangonel's 4x T4, `SAGUARO_QFN_EP` on vs off: one chat with drafting, 4 chats, a long read;
   clocks locked; the KL witness against the unsplit run.
6. The 2x Tesla P40 box, the same A/B - and there, the sm_61 staged expert-kernel family first
   (`ref/DESIGN-per-arch-kernels.md:48-50`), EP after.
7. A parity witness that the EP'd window's logits equal the unsplit run's (§4.3's rows-not-partials
   claim) - on a card, since it is about the expert kernels' bit-identity across cards.

**Not owed, and why:** no build or compile test (nothing was built), no CPU test (the plan names
none, and the follow-up job's step 7 is where the CPU tests belong - the re-partition and the exchange
sizing as pure functions in the `src/ds4/ds4_ep.hpp` + `tests/ds4_ep_test.cpp` shape).

## Open questions

The design's own six are at `DESIGN-qwen4-ep.md` §6; in short:

1. **Is the 92 tok/s bandwidth-bound or overhead-bound?** The gate on everything. §3.0, §5.1.
2. **Does the 2x T4 figure (97.9) reproduce against the 4x (92)?** If it does, "use two cards" beats
   every option in §3.5, and the question becomes whether the box serves two models on two pairs
   instead (`ref/TOPOLOGY.md:52-55` says that runs for free and is not shipped).
3. **What harness produced `docs/BENCHMARKS.md:38`'s "1 / 2 / 4 at once 57.2 / 58.9 / 68.7"?** It sits
   oddly against the 97.9 headline on the same line. One sentence from whoever ran it decides whether
   §3.5's table overstates every option.
4. **The T4's BAR1 size.** Decides whether a cross-socket EP exchange can ever leave host memory.
   `lspci -s <bus> -v` on mangonel settles it; the design's 256 MiB figure is an inference.
5. **Is losing the adaptive VRAM/RAM tiers' rebalancing acceptable?** Neutral on 4x T4 (~9 GB free a
   card), possibly not on 2x T4 or a P40 - the switch would have to refuse there.
6. **Which box is the #16 reporter's?** §4.4 assumes the 2x P40 of `docs/BENCHMARKS.md:40` (no P2P,
   GPU0 on x8). If it is another box, the follow-up job's P2P gates change with it.

Two of my own, on top:

7. **The expert/dense split in §3.0 is derived, not measured.** 2.32 GB a token with 35 % experts
   follows from the geometry and the file size at an assumed 5.65 bpw average; the document's own
   `ref/DESIGN-per-arch-kernels.md:63` says ~1.8 GB at ~4.8 bpw. The *ratio* (a third experts) is
   what every estimate turns on, and it is robust to the bpw assumption - but §5.1 measures it
   directly, and the design should be re-read against that measurement before any code is written.
8. **Whether the 70 W cap binds.** Every number in §3.5 assumes the 67-71 % of peak survives four
   cards working at once. Today three of four are idle during a token. If the box is power-limited the
   gain is below the roofline by however much the clocks drop, and §5.4 is the check.

## How this run was carried out

- Relative paths only; no `cd` out of the worktree (one `cd engines/qfn` inside it, harmless and
  undone by the next call); nothing read, listed or written outside it - no `/tmp`, no `/opt/llm`, no
  other `/data/llm` folder.
- No GPU: no CUDA/HIP test binary, no engine, no `nvidia-smi`. Nothing was compiled or run.
- No sub-agents; every step done in the main session, one request at a time.
- Unattended: no question asked, no permission sought. The plan's four steps were carried through to
  the report and the commits.
- `git add` named the files changed, never `-A`; no `git stash`, no `pkill -f` / `pgrep -f`; no
  `Co-Authored-By`, `Claude-Session` or `Assisted-by` lines. `scratch/` was not needed.

### Commits

| commit | |
|---|---|
| `a7a9ae1425` | step 1 - §1, how the QFN decode step runs a layer today across the split |
| `fae2817e74` | step 2 - §2, how DS4's expert parallel works |
| `889ba5c56d` | step 3 - §3, the options and their estimates |
| `06c489c3ac` | step 4 - §4, the recommendation, the switch, exactness, the other backends, the steps; §5, §6 |
| `a7ddfec0df` | the review pass over all four sections (the corrected citations, the summary aligned with the recommendation, the estimate table's absolute tok/s, the two inferences marked) |