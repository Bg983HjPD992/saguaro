# REPORT-port-poly-defect-audit — the five PolyStrata Qwen4 defect classes, audited against our tree

**Task:** `PLAN-port-poly-defect-audit.md` — top-10 item 7 of `REPORT-up-poly-1207.md`: a
defect-class audit of the five upstream PolyStrata bug-fix commits (`ebd4158ae`, `811d80deb`,
`8161c2835`, `740d1459f`, `d72af6801`) against our QFN tree, porting whatever applies.

**Verdict, up front: nothing to port.** All five bug classes were checked against our tree and
none exists in a form that needs a fix. Four are structurally absent (our engine diverged from
PolyStrata's `engine/src/poly/` and never had the construct the bug lived in); one — the
`block_sum` WAR race — is already fixed in our tree, with the same leading barrier and a comment
naming the race. The one item the source report flagged "audit + fix" (the 16B expert-slot
alignment) is a non-issue here: our expert slots are 256-byte aligned, a strict superset of the
16B alignment upstream added. No code changed, so there is nothing to build, no test to run, and
no on/off switch to grade. The evidence for each verdict is below, anchored to file:line so the
manager can re-check every claim without a GPU.

---

## 1. Source recovery and method

The plan cites `/data/llm/saguaro-q1-up-poly-1207/REPORT-up-poly-1207.md` and an upstream clone,
both off-limits under the run brief (stay inside the worktree). Both were recovered from this
repo's own git history instead, no network operation:

- The source report: `git show saguaro/q1-up-poly-1207:REPORT-up-poly-1207.md` → 411 lines,
  copied to `scratch/port-poly-defect-audit/REPORT-up-poly-1207.md`. Item 7 is at lines 143-156.
- The five commits: all five hashes resolve as commits in the local object DB
  (`git cat-file -t <hash>` = `commit` for each), so their diffs were read straight from the
  object store into `scratch/port-poly-defect-audit/diff-<hash>.txt` (232 / 75 / 34 / 57 / 868
  lines). No external clone was needed.

Method: for each commit, read the upstream diff to extract the exact bug class and the fix, then
search our tree for the construct the bug lived in. A bug class is "applicable" only if our tree
has the same construct in the same vulnerable shape. Where our tree has the construct but already
handles it, the verdict is "already fixed" with the anchor. Where our tree lacks the construct,
the verdict is "not applicable" with the evidence of what we have instead.

---

## 2. Per-commit findings

### 2.1 `ebd4158ae` — 16B expert-slot alignment (+ swap drain on resize) — NOT APPLICABLE

**Upstream bug.** In PolyStrata's MoE expert arena, 16 of 41 UD-IQ2_XS layers landed at
`slot_bytes % 16 == 8`, which silently disabled the 16B `cp.async` expert-load path (the vector
load requires 16B alignment). The fix aligned every expert slot to 16B and drained in-flight swaps
on resize. The source report flagged this "audit + fix" because "our packs are the same GGUFs."

**Our tree.** The expert arena is `ExpertCache`. Its slot stride is computed in
`engines/qfn/include/strata/core/expert_cache.hpp:134`:

```cpp
static int64_t slot_stride(int64_t blob, int64_t guard = 0) { return (blob + guard + 255) / 256 * 256; }
```

Every sized slot's arena stride is rounded up to a multiple of **256 bytes** — a strict superset
of the 16B alignment upstream added. `open_sized` accumulates that stride per slot
(`engines/qfn/src/core/expert_cache.cpp:574-579`), with the comment at lines 575-576 stating the
intent outright: *"256-byte aligned slots, so every blob starts where the kernels' vector loads
expect it."* The arena base is a `cudaMalloc`/VMM allocation (256B+ aligned), so
`device_slot(slot) = base_ + off_[slot]` is 256B-aligned for every slot regardless of the GGUF's
raw `slot_bytes`. A slot can never land at `8 mod 16`, so the 16B `cp.async` path is never
disabled by misalignment.

The swap-drain half of the commit targets PolyStrata's `Swap` mechanism, which our tree does not
have (our expert residency is `ExpertCache` fill/evict, not a swap ring).

**Verdict: not applicable.** Our 256B slot stride already subsumes the fix. Nothing to change.

### 2.2 `811d80deb` — `--kv-resident` QSA `idx_pool` OOB at ≥32K — NOT APPLICABLE

**Upstream bug.** Under `--kv-resident`, PolyStrata capped the QSA indexer pool (`idx_pool`) to
the resident KV slot count while still scoring the full `max_context`, so the indexer read past
the pool's end and crashed at ≥32K context.

**Our tree.** The indexer pool is sized in `kv_plan`
(`engines/qfn/src/core/layer.cpp:1509-1527`). Line 1513 sets
`p.pooled_rows = max_cells / s.idx_block + 2` from the **full** context. Under `--kv-resident`
(mode 1, lines 1523-1524) only `p.slots` is capped to the resident page count — `p.pooled_rows`
is left at its full-context value. The drafter ring (mode 2, line 1521) sets `p.pooled_rows = 2`
with the comment *"the drafter has no indexer."* The pool is allocated with `p.pooled_rows`
(`engines/qfn/src/core/layer.cpp:2871-2874`, and via the elastic pools at lines 2770/2832). So
the indexer pool is always full-context sized even when the KV pages are streamed; the upstream
bug (pool capped under `kv_resident` while scoring the full context) cannot occur.

**Verdict: not applicable.** Our indexer pool is decoupled from the KV-resident cap.

### 2.3 `8161c2835` — MTP `draft_input_q4` MMQ crash on lent buffers — NOT APPLICABLE

**Upstream bug.** PolyStrata's MTP drafter reused the prompt's `draft_input_q4` buffer via a
`prompt_lent_`/`work_lent_` mechanism; when the prompt buffer was lent, the MMQ projection read a
buffer sized for the wrong row count and crashed.

**Our tree.** The MTP drafter carves **all** of its buffers (`emb_`, `en_`, `xq_`, `e2_`, `hn_`,
`h2_`, scratch) out of its own dedicated `arena_`
(`engines/qfn/src/core/mtp.cpp:539-572`; the `cudaMalloc(&arena_, count.used)` is at line 572,
with a bump allocator carving the buffers at lines 570-575). There is no `prompt_lent_` /
`work_lent_` / `kStageRows` / `draft_input_q4` / `lin()` "prompt MMQ path" anywhere in our tree
(grep confirms zero hits). Our tree's "lent" concept (`resident_lent_slots`,
`complement_lent_slots_`) is expert-cache slot lending, unrelated to MTP buffers.

**Verdict: not applicable.** Our MTP drafter owns its buffers; there is no lent-buffer path.

### 2.4 `740d1459f` — `block_sum` WAR race + DFlash2 window clamp — ALREADY FIXED / NOT APPLICABLE

This commit has two halves; both are already handled in our tree.

**(a) `block_sum` write-after-read race.** Upstream: a fast thread could overwrite `scratch[0]`
before a slow thread had read the previous result, because the reduction reused the scratch array
without a barrier on entry. **Our tree already has the fix.** `block_sumf`
(`engines/qfn/src/kernels/cuda/gr.cu:85-101`) and `block_sum` (`gr.cu:112-124`) both open with a
leading `__syncthreads()` (lines 90 and 113), and the comments name this exact race: *"a fast
thread can overwrite `scratch[0]` before a slow one has read the previous result"* (lines 88-89,
110-111). The same safe pattern is in `engines/qfn/src/kernels/cuda/ple.cu:74-87` and
`engines/qfn/src/prefill/kernels.cu:96-108`. The source report asked to "racecheck our df2 head
reduction"; our DFlash2 head is `native_mmvq` (a matrix-vector multiply, `dflash2.cpp:481`), not
a `block_sum` reduction, and the `block_sum` reductions that do exist are already barrier-guarded.

**(b) DFlash2 draft-window clamp.** Upstream: a user-configurable draft window could exceed the
drafter's ring capacity. **Our tree validates the window at load.** `window_` is pack-derived and
checked against the ring at `engines/qfn/src/core/dflash2.cpp:170`:
`window_ + 16 > kRing` → the pack is refused ("the pack's shape is not the Flash-Next drafter this
engine was written for"). The draft count is the compile-time constant `kDrafts`
(`engines/qfn/include/strata/core/dflash2.hpp:36-37`, `kRing = 2064`). There is no
user-configurable window that can exceed drafter capacity.

**Verdict: already fixed (a) / not applicable (b).** Nothing to change.

### 2.5 `d72af6801` — Qwen4 80K+ multi-turn corruption + 32GB PLE warmer — NOT APPLICABLE (all sub-items)

The source report scoped this as "audit stream-sync/ahead/NaN-router; I: PLE page warmer (we have
none; `ngram.cpp:37 g_ple_prefetch` is read-ahead only)." Each sub-item:

- **Stream sync / `ahead_` invalidation / `shared_ahead_` prefetch gating.** These are
  PolyStrata `engine.cpp` constructs (the `up_` upload stream, the `stage_` staging buffer, the
  `ahead_` prefetch groups, `shared_ahead_` prompt chunks, and the `mirror_give`/`shrink_cache`/
  `read` sync points). Our tree has none of them (grep: zero hits for `attn_piece`, `codes_read`,
  `shared_ahead`, `vram_ahead`, `ahead_slots`, `prefetch_k`, `mirror_give`). Our expert staging is
  a different architecture (`expert_source.cpp`, the `prefill.cpp` stager, `qfn_prefetch.cpp`)
  that synchronizes its streams at the relevant points (`expert_cache.cpp:809`,
  `peer_experts.cpp:102-103,234`). The specific race (upload stream writing the staging buffer
  while a reader does not synchronize) would require our tree to have the same multi-stream
  upload/staging/prefetch pattern with the same sync gaps; it does not. **Not applicable.**
- **BasinKV transfer-plan sizing.** No `basinkv` / `transfer_cap` / `kMaxTransferCap` anywhere in
  `engines/qfn`. **Not applicable.**
- **`attn_piece` Q8-vs-FP16 dispatch.** No `attn_piece` in our tree. **Not applicable.**
- **Router NaN guard.** Our always-on routers are guarded. `native_router.cu` sets
  `if (__isnanf(values[i])) values[i] = -FLT_MAX;` before the top-K selection, and its expert
  index is lane-based (`lane + i*32`, in range by construction). `router_top10.cu` uses a sentinel
  `bi = n_expert` with guards `if (tid == 0 && ix < n_expert)` (line 169) and
  `if (bi >= n_expert) break;` (lines 252, 359). So the always-on path never emits an
  out-of-range expert ID on NaN logits. **Guarded.** (One narrow observation on an opt-in kernel
  is in §5.)
- **PLE warmer budget.** Our tree has no background PLE page warmer. The only PLE prefetch is the
  read-ahead in `engines/qfn/src/kernels/ngram.cpp` (`g_ple_prefetch`, `prefetch_keys`/
  `prefetch_tickets` at lines 246, 434-438, 581), which is exactly what the source report noted
  ("read-ahead only"). There is no 32GB warmer budget to bound. **Not applicable.**

**Verdict: not applicable across the board.**

---

## 3. What changed

**Nothing.** No source file, no build file, no doc, no switch. The audit found no applicable bug
class, so there was nothing to port. `serve/qfn_engine.py` was not touched (no `engines/qfn`
change, the generated-file rule not engaged). `saguaro.py`, `VERSION`, `CHANGELOG` untouched.

## 4. Tests run and their results

**None.** With no code change there is nothing to build and no test to run; the plan's build/test
step ("build into a NEW dir, CPU/syntax tests only, prove with the repo's exact tests") is
conditional on a ported change, and there is none. The audit is a static code analysis; every
verdict above is anchored to a file:line the manager can re-read. No GPU run, no engine run, no
`nvidia-smi`, no CUDA/HIP binary loaded on a card.

## 5. Observations (not part of the upstream commits, not fixed here)

- **`route_prior.cu` sentinel gap (opt-in, off by default).** The cache-conditioned routing kernel
  `route_prior_k` (`engines/qfn/src/kernels/cuda/route_prior.cu`) seeds its best-index sentinel at
  `be = 1 << 30` (line 57). If **all** of a token's logits are NaN, the selection loop
  (`if (s[i] > best)`, line 60) never fires, the sentinel survives the warp reduction, and the
  kernel emits `id[rank] = 1 << 30` (line 69, an out-of-range expert ID) and performs an
  out-of-bounds write `s[be >> 5]` (line 68, `be >> 5 = 1<<25`, far past the `s[V]` array). This
  is a real but narrow memory-safety gap. It is **out of scope** for this task: it is not touched
  by any of the five upstream commits, it is opt-in (`SAGUARO_ROUTE_PRIOR`, "changes the output",
  off by default per the file header), and it requires the degenerate all-NaN-logits case. Our
  always-on routers are guarded (§2.5). Flagged as a potential follow-up, not fixed here, to keep
  the task within "port exactly what the upstream commits do."

## 6. GPU tests left to the manager (none owed)

The source report's §5 P7 row lists the on-card checks that *would* be owed if a defect class had
been ported: "racecheck (compute-sanitizer) on the df2 head reduction + the 16B slot path on our
UD packs; idx_pool bounds at 256K/1M on 9070 XT." Since no bug class applies and no code changed,
**none of these is owed.** For the manager's reference, the host classes the audit touched and
their applicability had a fix existed:

- **RX 9070 XT gfx1201 (HIP):** would have applied (the 256K-1M context class the `idx_pool`
  audit concerns; the UD-IQ2_XS packs the slot-alignment audit concerns).
- **4x T4 sm_75 (CUDA):** would have applied (the survey's owed row; same packs).
- **P40 sm_61 (CUDA):** would have applied to a single-P40 build (no sm_70+ intrinsic added by any
  of these commits).
- **Mac Metal:** not applicable (no Metal path for the Qwen4 MoE expert/indexer paths these
  commits touch).

No card script is provided because there is no change to grade on/off or exactness; the plan's
card-script rule ("print per class: exactness and speed on vs off") presupposes a ported change
with a switch, and there is none.

## 7. Open questions

1. **The source report expected work here** ("Risk/effort: S-M, 8-16 h"; "the slot-alignment item
   is concrete and measurable on our quants"). The audit's finding is that the hypothesis behind
   that estimate — "these bug classes could exist in ours, because we run the same GGUFs" — does
   not hold for our tree: our engine diverged from PolyStrata's `engine/src/poly/` and either
   never had the vulnerable construct or already handles it. If the manager wants independent
   confirmation beyond the code anchors, the §6 checks can be run on card, but they are not owed.
2. **The `route_prior.cu` sentinel gap (§5)** is a real, narrow, opt-in memory-safety issue found
   incidentally. It is out of scope for this task; whether to fix it (a one-line sentinel guard)
   is the manager's call as a separate item.

## 8. Disclosures

- No GPU run, no engine run, no `nvidia-smi`, no CUDA/HIP binary loaded on a card; no build was
  run (nothing to build).
- Nothing outside the worktree was read, listed, or written. The plan's cited `/data/llm/...`
  paths were not touched; the source report and the five diffs were recovered from this repo's own
  git history (`git show saguaro/q1-up-poly-1207:...`, `git cat-file`/`git show <hash>`), no
  network operation.
- `serve/qfn_engine.py` untouched (no `engines/qfn` change — the generated-file rule not
  engaged); `saguaro.py`, `VERSION`, `CHANGELOG` untouched.
- The scratch evidence (the recovered report, the five diffs) stays untracked under
  `scratch/port-poly-defect-audit/`.
- This report is force-added past the shared `info/exclude` that names `REPORT-*.md`, the house
  way (precedent `9d2234182`); the PLAN stays uncommitted per the plan's own line.
- Named-path commit (git add of the named file only, never `git add -A`), no Co-Authored-By /
  Claude-Session / Assisted-by lines, no sub-agents.