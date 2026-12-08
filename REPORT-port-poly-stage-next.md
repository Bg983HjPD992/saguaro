# REPORT-port-poly-stage-next

Task: `PLAN-port-poly-stage-next.md` — port PolyStrata PR 538 (+ `837329d59`), which is
REPORT-up-poly-1207 top-10 item 9, "`--stage-next` without the ring: gather-ahead for unpinned
sources." Role: coder. Base: `saguaro/dev` @ `ec20e9978` (VERSION 1.3.5-dev). Date: 2026-12-08.

## VERDICT — NO CODE CHANGED: the item does not apply

The plan directs: "If the report marks it 'evaluate' or conditional, answer that first in a REPORT
and stop if it does not apply." Item 9 is conditional — "Diff our `FileExpertSource` upload path
first — if HIP pins, the no-pinned case may not apply." I answered that conditional against our tree
first. Result: the gather-ahead capability PR 538 adds is **already present** in our tree, so there
is nothing to port. No engine, serve, docs or test file was touched; the tree is byte-identical to
base apart from this report.

## The conditional, answered

**What PR 538 fixes (upstream).** On HIP (and Windows without `STRATA_POLY_MIRROR=1`), a read's
out-of-VRAM experts have no pinned copy, so upstream's `stage()` copies them on the CPU from the
mapped file into two 64 MiB pinned buffers and the engine's thread waits for that before it enqueues
the layer's work — about 45 ms/layer on an RX 5700 XT, ~1.8 s of a 12.3 s 6,000-token read. The fix
is `Engine::next_gather()`/`next_copy()`: background threads lay those experts into pinned buffers
while the layer before is multiplied, and the upload stream copies them into the staging buffer
behind the layer's last call. Same MD5, +11.9% prompt.

**Our tree already has that mechanism: the `Stager`.** `struct Stager`
(engines/qfn/src/prefill/prefill.cpp:606) exists for exactly this case. Its own header
(prefill.cpp:601-605): "the experts the arena could not pin ... are copied into pinned buffers by
these threads, ahead of the launches. Copied in line by the launching thread they left the GPU
without queued work while each ~2 MB memcpy ran (~15 s of a 32K prompt on IQ3_S)." It is a
`kRing`-deep (default 16, `SAGUARO_STAGER_RING`) set of pinned host buffers filled by dedicated
threads (`SAGUARO_STAGER_THREADS`, up to 32 on the SSD profile) ahead of the DMAs; the launching
thread blocks only when the stager is behind (`Stager::wait`, prefill.cpp:753-756).

**Wiring** (prefill.cpp:5587-5626): per routed expert, `m.src->pinned(l, e)` true → DMA straight
from the page-locked arena; false → the job is queued to the stager (`job_of`), and `stage_one`
waits on the stager's copy (`m.stager->wait`) and then DMAs. So the "the engine's thread made that
copy itself" case PR 538 removes does not arise here — the stager's threads already make it ahead of
the launches.

**The no-pinned case does occur on HIP, and the stager covers it.** The stager is built
unconditionally in `Prefill::init` (prefill.cpp:1688-1721) — there is no CUDA/HIP gate — and its
buffers fall back to pageable when `cudaHostAlloc` is refused (prefill.cpp:641-646). On the ROCm arm
the resident mirror is in fact often not pinned: engines/qfn/include/strata/core/expert_source.hpp:748-752
documents "`pin = false` is ordinary pageable memory (the ROCm arm: large pinned allocations can fail
there, and it is what the HIP measurements used)", and `FileExpertSource::pinned()`
(engines/qfn/src/core/expert_source.cpp:5050-5061) returns false for those, routing them through the
stager. So the no-pinned case is real on HIP here — and it is already handled.

**The ring half (`837329d59`) is likewise already had.** The survey report itself classes it AH:
"our stager already pipelines ('the next layer's experts arrive during its attention half',
prefill.cpp:225-290)." Our streamed ring (`ring_cap`/`ring_bytes`/`ring_slots`, prefill.cpp:217-325)
plus `SAGUARO_PREFILL_STREAM_AHEAD` (default on, prefill.cpp:184-191) is that pipelined schedule.

Neither half of the port has an unfilled landing site.

## What changed / files

Nothing. Research artifacts only, under gitignored `scratch/`: the cited report
(`scratch/REPORT-up-poly-1207.md`), the PR 538 diff (`scratch/pr538.diff`) and the `837329d59` diff
(`scratch/837329d59.diff`).

## Tests run and their results

None. No source changed, so the plan's "build into a NEW dir / CPU tests" step is moot. Per the run
constraints: no GPU binary, no engine, no `nvidia-smi` (not even a query), nothing outside the
worktree.

## Open questions / caveats for the manager

1. **Is the +12% already captured?** Upstream's number is on their `strata-poly` engine, which has
   no stager equivalent. Our stager was added and measured for the same class of stall (~15 s saved
   on a 32K IQ3_S prompt, prefill.cpp:601-605), so the benefit should already be realized. A HIP-card
   A/B (stager threads up vs `SAGUARO_STAGER_THREADS=1`) would confirm, but that is a GPU run and is
   out of scope here.
2. **Cross-layer overlap.** PR 538 gathers a layer's ahead-experts one layer ahead; our stager is
   per-layer but runs ahead of the DMAs, and the streamed ring adds cross-layer pipelining. Wanting
   PR 538's extra cross-layer overlap would be a new feature built on our stager, not a port of it.
3. **PR 538 is CLOSED upstream** (never merged into the surveyed `main`; head `61c0ef9e5`). Even had
   it merged, the mechanism is redundant here.
4. The survey's wording "the *gather* variant for unpinned/HIP sources is new" does not match the
   current tree — the `Stager` is that gather variant. Flagged in case the survey predates the
   stager, or means upstream's `--stage-next` specifically (a feature our tree does not carry and,
   per the above, does not need).

## Method / provenance

- The cited report was not reachable at the plan's `/data/llm/...` path (outside the worktree), so
  it was recovered from this repo's git history (`git show 24c790e68`) into
  `scratch/REPORT-up-poly-1207.md`.
- `837329d59`'s diff is in the worktree's own object database (reachable via `refs/poly/*`); saved
  to `scratch/837329d59.diff`.
- PR 538 is not in the worktree; its diff and metadata were read with `gh` from the public
  `simplexai-labs/PolyStrata` repo — the single network operation, disclosed — into
  `scratch/pr538.{diff,json}`.
- No path outside the worktree was read, listed or written. No GPU, engine or `nvidia-smi`. No
  sub-agents. No attribution lines.