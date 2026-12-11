# FIX-REPORT for onemode-review-a — the fixes to REVIEW-RESULT's findings

Fix pass over `REVIEW-RESULT.md` (review of `v1.3.6-rc1..13977dc7af` against `PLAN-onemode-review-a.md`). Branch
`saguaro/q1-onemode-review-a`, HEAD now `8bc60a9fa7`. Two commits land the fixes: `2bc460924a` (F1) and `8bc60a9fa7`
(F3). F2 is documented, not changed. No GPU work, no engine binary, no `nvidia-smi`; the plan names no test modules, so
none were run — the edited translation units were instead compiled under the real CUDA build flags (see "Verification").
Only the three engine files and this report were touched; `serve/qfn_engine.py` was not edited (the fixes are all in
C++); nothing outside the worktree was read, listed or written; no attribution lines; no sub-agents.

> **Line numbers here are post-fix.** `REVIEW-RESULT.md` cites pre-fix numbers; the F1 edits shift `generate.cpp` by +2
> from 17722 on and `verify.cpp` by +7 from 5070 on, and the F3 comment shifts `mtp.cpp` by +1 from 2069 on.

The task's rule — fix every FIX-FIRST finding and the cheap nits — maps onto the review's ranks: **F1** is the sole
FIX-FIRST finding (the review's own words: "FIX-FIRST on F1 alone"), **F3** is the sole NIT, and **F2** is MINOR (the
review: "Everything else is mergeable"). F1 and F3 are fixed below; F2 is explained.

---

## F1 — SHOULD FIX (FIX-FIRST) — FIXED

**An error return leaves the overlapped commit in flight; the next window's `stage_batch` can rewrite its input words.**
Silent state corruption: the slot's following windows emit wrong tokens (or trip a non-finite later) with no `ERR` and no
crash. Reachable only when `batch_mtp` is on (the default with `--batch 2+`), a draft/commit CUDA call fails on a
BYIELD'd read, and the same slot is re-staged in the next window faster than the commit's sub-millisecond execution.

The overlap itself is correct on every path that reaches `wait_commit` (the review re-derived this and it stands). The
omission was two error returns that bail while the commit graph is already queued on `cs_`, so `stage_batch`'s rewrite of
the `h_commitb_` words (keep counts, positions, `pthw` blocks) is not stream-ordered against the in-flight commit's
captured copy node, which reads those words at kernel-execution time. The piped path already guards exactly this race
(`dcommit_live_`, `verify.cpp:5126-5129`); the serial overlap path introduced here had no equivalent. Both error returns
now drain before bailing.

### What changed — `engines/qfn/src/program/generate.cpp` (commit `2bc460924a`)

The residual-row copy / `slot_mtp[b]->draft(...)` failure path (the review's `generate.cpp:17722`) returned `false`
without reaching `wait_commit` (the normal drain, `generate.cpp:17731`), leaving the graph in flight and `commit_pending_`
set. It now drains first (`generate.cpp:17721-17724`):

```cpp
std::printf("ERR batch MTP slot %d: %s\n", b, err.c_str());
std::string drain;
(void) ver.wait_commit(drain);   // this window's overlapped commit is queued: drain it before the bail, or the next
                                 // window's stage_batch rewrites the h_commitb_ words the in-flight graph reads ...
return false;
```

`wait_commit` is gated on `commit_pending_` and clears it before the event sync (`verify.cpp:4303-4315`), so the drain is
a no-op when the commit was never queued async (the synchronous branch, the layer-split `next_ != nullptr` recursion, or
`g_commit_async` off) and drains it otherwise; its result is ignored because we are already bailing. This is the review's
fix sketch ("drain (`ver.wait_commit`, ignoring its result) on the `17722` error path").

### What changed — `engines/qfn/src/core/verify.cpp` (commit `2bc460924a`)

The `cudaEventRecord(commit_done_, cs_)` failure path (the review's `verify.cpp:5069-5070`) returned `false` with the
graph launched at `5059` but `commit_pending_` never set, so even a later `wait_commit` (gated on `commit_pending_`) would
not drain it. It now falls back to a stream sync before returning, so nothing is left launched-and-untracked
(`verify.cpp:5069-5077`):

```cpp
const cudaError_t re = cudaEventRecord(commit_done_, cs_);
if (re != cudaSuccess) {
    // the graph is launched: drain it before returning, or the next window's stage_batch rewrites
    // the h_commitb_ words this commit reads at kernel-execution time (as dcommit_live_ guards the piped path)
    const cudaError_t se = cudaStreamSynchronize(cs_);
    err = std::string("verify: batch commit event: ") + cudaGetErrorString(re);
    if (se != cudaSuccess) err += std::string("; drain: ") + cudaGetErrorString(se);
    return false;
}
```

This mirrors the synchronous branch immediately below (`verify.cpp:5080-5083`) and the review's sketch ("on the
event-record failure at `verify.cpp:5070` fall back to `cudaStreamSynchronize(cs_)` instead of returning with the graph
launched and untracked"). The event error is still surfaced (the caller prints `ERR` and bails); the sync only guarantees
the launched graph has landed by the time we return. If the sync itself fails, both errors are reported.

### Scope check — no other error return skips the drain

The only `return false` between the commit queue (`generate.cpp:17642`) and the drain (`generate.cpp:17731`) is the one
fixed above. `17644` (the `commit_slot_prefixes` call itself failing) is covered by the `verify.cpp` fix for its one
in-flight sub-case (`5070`); the other pre-launch failures there (`5032`, `5053`, `5062`, `5065`, `5067`) return before
any graph is launched, and the `5075` sync-failure leaves the stream in an error state (the review does not flag it, and a
second sync cannot do better). The non-finite-logits path (`generate.cpp:17669-17681`) `continue`s rather than returns, so
it still reaches the drain. The adapt-failure return (`generate.cpp:17741`) is after a successful `wait_commit`.

---

## F2 — MINOR — NOT CHANGED (documented)

**A handed-off slot's save can be deferred past a crash; only the K/V cache is lost, not the conversation.**
`persist_slot(admit_slot, ..., "it takes another conversation")` (`generate.cpp:28207`) is refused while `pipe_inflight()`
(`generate.cpp:18954`, "pipelined groups in flight") and retried by `turn_tick` each pump tick (500 ms). If the process
dies in that window the slot's prompt+first-token K/V cache is not on disk; on restart the conversation is re-read from
its prompt.

**Why not changed.** This is the review's MINOR, not a FIX-FIRST finding or a nit ("Everything else is mergeable"), and
there is no cheap, safe fix:

- The consequence is bounded and benign — a re-read cost on restart, not a correctness loss and not token loss ("the
  tokens themselves are not lost"); the deferral window is one pump tick, not unbounded (`pipe_drain`,
  `generate.cpp:18859-18864`, waits for `pipe_inflight()`, which includes `gate_t`).
- The refusal is the `pipe_inflight()` guard doing its job: a slot whose pipelined group is in flight must not be saved
  mid-write, or the save could capture inconsistent state. Closing the crash window would require either draining the
  pipe synchronously at hand-off (blocking the pump — a behaviour change) or otherwise weakening a correctness guard.
  Both are design trade-offs beyond a review fix, and the review offers no fix sketch for F2 (unlike F1), ranking it
  mergeable as-is.

Changing it would risk the save-once correctness the review confirms (`98a0e37e52` is "otherwise correct") for a restart
performance nicety. Left as-is; flagged here so the manager can weigh a deliberate follow-up if the re-read cost ever
matters.

---

## F3 — NIT — FIXED

**The gated chain skips the global draft-timing diagnostics, and the comment claims the slot path never enables them.**
With `SAGUARO_DRAFT_TIMING=1`, `draft()` records round/step/gap/tail timing into the file-scope global `g_dt`
(`mtp.cpp:1874-1877`, `1893`), but the slot's gated chain (`draft_gate_launch`/`draft_gate_poll`) records nothing, so the
report line silently undercounts rounds and steps. Diagnostics only — no token, behaviour or performance effect — and the
omission is deliberate ("the gate's phases differ (no waits here)"). The inaccuracy is the claim that "the slot path never
enables them": the flag is process-global, so enabling it for the main drafter enables it for the slot drafters too, whose
rounds then vanish from the figures.

### What changed — `engines/qfn/src/core/mtp.cpp` (commit `8bc60a9fa7`)

Comment-only reword of the `draft_gate_launch` header (`mtp.cpp:2069-2071`):

```
// diagnostics stay with draft(): the gate's phases differ (no waits here).  The flag is process-global (g_dt reads
// SAGUARO_DRAFT_TIMING once), so a slot drafter with it on records nothing through the gate - the report counts
// draft()'s rounds only.
```

This is the review's cheap option ("A one-line comment fix ... would settle it"). The alternative (counting gate rounds
without the event pairs) would add recording to the gated chain — a behaviour change to a path the review verified line by
line as faithful to `draft()`'s gated branch, and the omission is intentional, so it is out of scope for a nit fix. No
code path changes; the gated chain's verified behaviour is untouched.

---

## Verification (CPU-only — no GPU, no engine run, no `nvidia-smi`)

The plan (`PLAN-onemode-review-a.md`) names no test modules and forbids GPU runs / the full suite, so no test module was
run. The three edited translation units were instead compiled under the project's real build flags to confirm the edits
are well-formed:

- Configured the engine with `cmake -S engines/qfn -B scratch/build -G Ninja -DSAGUARO_ENABLE_CUDA=ON
  -DSAGUARO_BUILD_TESTS=OFF -DCMAKE_BUILD_TYPE=Release` (CUDA 13.1 toolkit; `scratch/` is git-ignored, so the build tree
  is not committed).
- Built exactly the three edited objects with `ninja`: `strata_engine.dir/src/core/verify.cpp.o`,
  `strata_engine.dir/src/core/mtp.cpp.o`, `strata.dir/src/program/generate.cpp.o` — **all three compiled clean**. The
  only two warnings (`verify.cpp:4094` and `generate.cpp:18821`, both `-Wunused-variable`) are pre-existing and outside
  every edited span.
- Additionally syntax-checked each file standalone with `g++ -std=c++20 -fsyntax-only` against the toolkit includes — all
  clean (the project builds at C++20, `CMakeLists.txt:72`).
- The edits add no new symbols, headers or signatures (a `std::string` drain variable + an existing `wait_commit` call;
  an error-branch restructure; a comment), so linking and the rest of the tree are unaffected. The full engine build and
  the ctest CPU modules are the manager's item below.

No GPU binary was run, no engine was started, no card was touched.

---

## GPU work left to the manager (not run here — no GPU, no engine build, no `nvidia-smi`)

Carried from `REVIEW-RESULT.md` §"GPU work left to the manager", with F1's path updated to test the fix:

1. The full engine build (CUDA toolkit) + the ctest CPU modules on the build tree (`window_plan_test`,
   `fast_lane_test`, `batch_groups_test`, `draft_policy_test`).
2. **F1's path after the fix** (the point of `2bc460924a`): inject a draft failure on a BYIELD'd read and confirm the
   commit drains before the bail and the next window's commit words are intact (no wrong-state slot afterwards); same for
   the `verify.cpp:5070` event-record fallback (inject an event-record failure and confirm the stream sync lands the graph
   before the bail).
3. A lone slot's window taking the solo launches with the commit overlapping the draft: the card timing the report quotes
   (the 1.9 ms synchronous draft vs the pump's ticks) and tokens identical to rc1 over a fixed prompt set (the KL harness).
4. The async gated chain with a second chat arriving and leaving: the `gate_t` hold, `pipe_drain` waiting for the chain,
   no `ERR` lines.
5. `native_qsa_indexer` `ROW`/`thw` staged positions and the `f16` half-precision append (the merge's `KT` dispatch) on a
   card.
6. The merge's `stp.*` ordinals against the slot-own `ks` session for a one-conversation window.
7. One-mode end-to-end on the cards: two alternating chats settle in their own slots (the CPU analog is `test_slot_solo`),
   a lone slot decodes at solo speed in place, and the `SAGUARO_COMMIT_SYNC=1` A/B is unchanged (the feature-OFF check).
8. The forced `batch_mtp` default: a `--batch 2+` start with `--mtp` drafts within the band; 3+ active conversations drop
   to one-row windows (the band) with no `ERR` and the same tokens.

F3 is comment-only and needs no GPU check. F2 is unchanged and needs no check.