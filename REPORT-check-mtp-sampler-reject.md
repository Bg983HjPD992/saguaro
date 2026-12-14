# REPORT-check-mtp-sampler-reject.md

Task: **check-mtp-sampler-reject** - PLAN item 3, "I12 - MTP sampler state after a rejected draft"
(§3.3 I12 of `REPORT-up-forks-1213.md`; upstream **ik_llama.cpp #3149, commit 791709b2e9d9**).
Class: WRONG OUTPUT - "keep the sampler state after a rejected draft": a draft that is rejected AFTER
advancing penalty/history state corrupts the next sample.
Run of 2026-12-14 on branch `saguaro/q1-check-mtp-sampler-reject` at `29b4387f77`. Static audit only -
no GPU, no code change, no sub-agents, no questions asked.

## Verdict

**DOES-NOT-APPLY.** The bug class is not present in this tree. A rejected draft does **not** advance the
sampler's penalty/history state here, so the next sample cannot be biased by it. No code, no NOTICE.md
credit, no test owed (the plan's "Not present -> ... no code" branch).

The reason is structural, not incidental: this engine's penalty history is **not persistent sampler state
that a draft could advance**. It is a pure function of the committed token sequence, rebuilt from scratch
before every verify window. There is no counter, buffer or flag that a draft proposes-then-rejects could
leave dirty. The design states the invariant the upstream bug violates, in as many words
(`engines/qfn/include/strata/kernels/sampler.hpp:111-112`):

> "row t is exactly the history plain decode counts when it picks the token after `window[t]`, **so drafting
> cannot change which tokens are penalised**."

## Evidence (file:line, all read this run)

### 1. The penalty history is rebuilt from the committed tokens every window

- `engines/qfn/src/program/generate.cpp:28117-28127` - before each decode window, the engine rebuilds the
  whole penalty-history stage from `consumed` and re-uploads it:
  `strata::kernels::penalty_rows(consumed.data(), consumed.size(), window.data(), T, hist_n, hist_stage.data())`
  then `cudaMemcpy(d_hist, hist_stage.data(), ...)`. `consumed` is the tail argument; nothing is carried over
  from the previous window except through `consumed` itself.
- `engines/qfn/include/strata/kernels/sampler.hpp:113-124` - `penalty_rows` builds row `t` as the last `h`
  tokens of `tail[0..n_tail)` followed by `window[0..t]`. `tail` is `consumed`; the only per-window addition
  is the current window's own tokens, which is what plain decode would have counted at that position.
- `engines/qfn/src/program/generate.cpp:27162-27164` - per request, `ver.set_history(hist_n > 0 ? d_hist :
  nullptr, hist_n)` binds the (rebuilt-every-window) buffer `d_hist`; `hist_n = min(penalty_last_n,
  kPenaltyWindowCap)`.
- `engines/qfn/src/core/verify.cpp:4051/:4058` - the window's head sampling reads that buffer
  (`hist_d_, hist_len_`); `engines/qfn/src/kernels/cuda/sampler.cu:130-152` builds the penalty bitmap from
  exactly that history row (the anchor the plan cites). The bitmap is a shared-memory scratch filled per
  launch from the passed row - it is not a persistent structure a draft could have mutated.

### 2. A rejected draft never enters `consumed`, the only thing the history is built from

- `engines/qfn/src/program/generate.cpp:28170-28171` - `a` is the accepted-draft count: `while (a < T - 1 &&
  window[a + 1] == outv[a]) ++a;`.
- `engines/qfn/src/program/generate.cpp:28186` - `ver.commit(a + 1, err)` commits the accepted prefix only.
- `engines/qfn/src/program/generate.cpp:28207` - `for (int i = 0; i <= a; ++i) consumed.push_back(window[i]);`
  pushes **only** the committed prefix `window[0..a]`. The rejected drafts `window[a+1..T-1]` are never
  appended. These are the only two `consumed.push_back` sites in the file (the other, `:27818`, is the
  prompt-token fill); there is no `consumed.clear/resize/erase` anywhere, so the sequence only ever grows by
  committed tokens.
- Consequence: the next window's `penalty_rows(consumed, ...)` tail cannot contain a rejected draft, and the
  current window's accepted rows (`t <= a`) see histories `consumed + window[0..t]` whose `window[1..t]` are
  all accepted drafts - identical to what plain decode would have. Rows past the rejection (`t > a`) are
  sampled but their draws are discarded (`engines/qfn/src/core/verify.cpp:4023-4025`: "a rejected row's draw
  is discarded, and no kept decision depends on a reused draw").

### 3. The recurrent state and the drafter's K/V are also rolled to the accepted prefix

- `engines/qfn/src/core/verify.cpp:5105-5113` (`commit_deferred`) - "one prefix per slot: rejected draft rows
  must not enter the recurrent state"; the commit writes `c[0] = n` (the accepted count) and positions only
  for `j < n`. `engines/qfn/include/strata/core/verify.hpp:13-18` documents that K/V cells past the accepted
  prefix are simply overwritten when those positions are processed again.
- `engines/qfn/src/core/mtp.cpp:2466-2468` (`stage_round`) - "#783 PR-i: the round runs for the cells up to
  the accepted row a (T = a + 1): the K/V of the rejected rows is not caught up." The drafter is staged from
  the accepted prefix, so a rejection does not leave the draft head's K/V advanced past the kept token.

### 4. The RNG is position-keyed, not a persistent counter a draft could advance

- `engines/qfn/src/core/verify.cpp:4023-4025/:4034` - row `t`'s draw is `Philox(seed, pos0 + t)`, "tied to
  the POSITION it samples, not to how the text was cut into windows." There is no running RNG state that a
  proposed-then-rejected draft could bump; the same position always draws the same uniform whatever the drafts
  were.

### 5. The coupled drafter's ring is re-staged from the committed tokens every round

The one place a drafter genuinely samples (and so could, in principle, carry state forward) is the coupled
path (`SAGUARO_SPEC_COUPLED=1` / `SAGUARO_SPEC_PROB=1`, off by default). It is clean for the same reason:

- `engines/qfn/src/program/generate.cpp:28239-28240` - after the commit and the `consumed` update, the next
  round's ring base is re-staged from the fresh sequence: `mtp.set_draft_history(consumed.data(),
  consumed.size(), outv[a])`.
- `engines/qfn/src/core/mtp.cpp:844-848` (`set_draft_history`) - stages the base into `h_chist_ + (cap - h)`
  via `coupled_hist_base` (= `penalty_rows(tail, n_tail, &next, 1, h, out)`), i.e. from `consumed` again.
- `engines/qfn/include/strata/kernels/sampler.hpp:78-89` - `coupled_draft_stage` copies `ring[cap - h, cap)`
  from the mapped host base each round; `coupled_draft_sample` writes draft `j` to `ring[cap + j]` and reads
  only `ring[cap + j - h, cap + j)` - the base plus this round's earlier drafts, never a stale slot at or past
  `cap + j`. A draft rejected in a previous round is overwritten or out of the read window; the ring base
  itself is rebuilt from `consumed'` (post-commit) every round.
- `engines/qfn/src/core/coupled_draft_test.cpp` (off-card, no GPU) already pins this arithmetic: "the penalty
  window each draft sees in the device ring ... is token for token the history row `penalty_rows` gives the
  verify row that checks it" (:8-9), checked over random window/accept/draft sizes (:94-103).

### 6. The remaining drafters and the batch path carry no penalty state to corrupt

- `engines/qfn/src/core/mtp.cpp:1549-1556` - the default (non-coupled) MTP drafter proposes a **greedy**
  argmax with no penalties (`sp.greedy = true; sp.temperature = 0; sample_tokens(..., nullptr, 0, sp, ...)`).
  It does not read or advance any penalty history.
- `engines/qfn/src/core/dflash2.cpp` and `engines/qfn/src/core/dmtp.cpp` - zero references to
  `penalty` / `sampler` / `SamplerParams` / `sample_tokens` / `hist` (grep this run). They are pure proposers
  fed the accepted prefix (`generate.cpp:28250-28259`: `dm.draft(dm_taps_dev, a + 1, p, outv[a], ...)`); they
  never touch the target's sampler state.
- `engines/qfn/src/core/verify.cpp:4907-4920` (`sample_rows`, the batch window) - sets `sp.penalty_last_n = 0`
  and passes `nullptr, 0` history: the batch path applies no penalties at all, so there is no penalty history
  for a rejected draft to corrupt there. (See open question 2 on whether that is intended for penalised
  batch requests - it is a different class from the one audited.)
- `engines/qfn/src/core/verify.cpp:2913-2923` - the in-graph pick is greedy-only (`nullptr, 0` history); a
  request that samples or penalises is re-sampled host-side in `run()` with the rebuilt `hist_d_`. No path
  samples with a history that a draft could have advanced.

## The two companions, (b) and (c) - perf halves, not correctness

The plan lists these as "the perf halves" / "cheap follow-ons"; neither is a wrong-output risk, and neither
applies as a bug here:

- **(b) "sample the pending MTP token only when needed."** An ik_llama-specific eager-sample avoidance. This
  tree has no eagerly-sampled "pending MTP token": the MTP drafter proposes a chain (`mtp.draft`, up to
  `max_t - 1` drafts) and the verify window samples the rows it must to check them. There is no speculative
  sample whose work is wasted on a rejection. Nothing to port.
- **(c) "bound KV-cell scans by used_max."** A scan-cost bound. The penalty/history scans this plan anchors on
  are already tail-window-bounded (`sampler.cu:126-131` takes `hlen = min(plen, history_len)` and reads only
  the tail; `penalty_rows` takes `min(h, avail)`). The KV side reads addressed cells rather than scanning an
  unbounded range on the decode/verify path, so there is no unbounded KV-cell scan for this item to bound.
  Left as a performance observation only; no code.

## What changed

Nothing. No engine, source, test, header or serve file was edited or created; `NOTICE.md` is untouched (no
port, so no credit owed); `serve/qfn_engine.py` untouched (the generator rule is moot). The sole artifact is
this report.

## Files

- **Committed:** `REPORT-check-mtp-sampler-reject.md` (this file), force-added past the shared
  `.git/info/exclude` that names `REPORT-*.md`, the house way.
- **Scratch (under `scratch/`, not committed):** `scratch/REPORT-up-forks-1213.md` - the upstream report this
  plan items against, recovered into the worktree (see disclosure 1). Nothing else.

## Tests run and their results

NONE. The plan names no test module, and the run brief permits running only the test modules the plan names;
the verdict is the plan's "Not present -> ... no code" branch, which owes no test. The evidence above is a
static trace at the cited file:line, every one of them opened this run. The off-card tests that already pin
the relevant arithmetic - `engines/qfn/src/core/coupled_draft_test.cpp` (coupled ring = verify-row history)
and `engines/qfn/src/kernels/sampler_parity.cpp` (`penalty_rows` layout, fixture 15 at :1040-1072) - were
read, not run; they cover the coupled path and the `penalty_rows` definition this verdict rests on, and a
DOES-NOT-APPLY verdict changes no code for them to re-check.

## The card test owed

None. No code changed, so there is nothing for a card to re-verify and no parity/A-B bar is owed. Had the
bug been present, the owed card test would have been: a penalised sampled request (frequency/presence penalty
on, `temperature > 0`, MTP or dflash2 drafting on) run long enough to hit repeated draft rejections, greedy-
seeded so the accepted token stream is deterministic, compared token-for-token against the same request with
drafting off (`--spec-min-p` / no MTP) - any divergence past the first rejection is the bias this item hunts.
That shape is recorded here only so the manager can see what was *not* needed.

## Open questions

1. **Dedup against `up-sweep-1213b`.** That worktree is unreadable from here (off-limits under the run
   brief). If that sweep covered ik_llama #3149 after 12-13, this verdict may duplicate it; the plan's window
   claim (this sweep 12-06..12-13) suggests not, but it is unverified.
2. **Batch path drops penalties (separate class, flagged not fixed).** `verify.cpp:4913` sets
   `penalty_last_n = 0` for every batch-window row. If a batch (`--batch` > 1) request asks for
   frequency/presence penalties, they are silently not applied, so a penalised batch answer can differ from
   the same request run solo. This is **not** the rejected-draft bug audited here (the batch path has no
   penalty history to corrupt); it is a pre-existing design choice or gap worth a separate look by the
   manager. No claim is made that it is wrong - batch windows may intentionally run penalty-free.
3. **The verdict's reach.** It is a static verdict on the code at `29b4387f77`. It holds for the paths
   traced (solo decode, batch, coupled, spec-prob, MTP, dflash2/dmtp, prompt read). A future change that
   makes the penalty history incremental (append-per-token instead of rebuild-per-window) or adds a
   persistent sampler counter would re-open item (a); the invariant to preserve is the one written at
   `sampler.hpp:111-112`.

## Disclosures

1. **How the upstream report was obtained.** The plan says to copy
   `/data/llm/saguaro-q1-up-forks-1213/REPORT-up-forks-1213.md` into the worktree. That path is outside this
   worktree and the run brief forbids reading any path outside it, so the same document was recovered from
   this repo's own git history instead - `git show 0a22a7d0aa:REPORT-up-forks-1213.md` (the final up-forks
   report, with §3.3 I12 and the §4 top-8 brief for this item) into `scratch/REPORT-up-forks-1213.md`. The
   I12 section read is the report's §3.3 row (:225) and its §4 item-3 brief (:254-259), not just the plan's
   summary. The earlier partial copy at commit `30a66eedad` (batches 1 only, no §3/§4) was discarded for the
   complete `0a22a7d0aa` version.
2. **Constraints honored.** No GPU of any kind (no CUDA/HIP binary, no engine, no `nvidia-smi`); nothing
   built; no sub-agents; no questions asked; relative paths only (plus the pre-approved venv python, unused);
   no path outside the worktree touched; never `cd`/`cd ..`/`git stash`/`pkill -f`/`pgrep -f`; scratch only
   under `./scratch/`; `git add` named-path only (never `-A`); no Co-Authored-By / Claude-Session /
   Assisted-by trailers; `serve/qfn_engine.py` untouched.
3. **Base.** Audited at `29b4387f77` on `saguaro/q1-check-mtp-sampler-reject` (the plan names
   `saguaro/q1-rel-139` = v1.3.9 as the item's origin base; this worktree's HEAD is the tree the audit reads).