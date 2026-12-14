# REVIEW-RESULT - check-mtp-sampler-reject

**Verdict: MERGE-WITH-NITS** (nits are cosmetic report-wording only; nothing blocks, no code change owed)

Reviewed `git diff 29b4387f77c9bfd8a05d72b5db7cd836dc330e3d..HEAD` (one commit `293c6ca6bc`, one file,
`REPORT-check-mtp-sampler-reject.md` +194, markdown only) read-only against
`PLAN-check-mtp-sampler-reject.md` and `REPORT-check-mtp-sampler-reject.md`. Worktree clean at review start.

## The verdict under re-verification

The coder's **DOES-NOT-APPLY** holds. I re-verified every load-bearing citation myself this run; all are
accurate (most exact, none more than 1 line off):

- **History is rebuilt per window from committed tokens only** - `engines/qfn/src/program/generate.cpp:28118-28126`
  (`penalty_rows(consumed, ..., window, T, hist_n, hist_stage)` + `cudaMemcpy(d_hist, ...)` inside the decode
  loop; report cites 28117-28127), `:27162-27163` (`hist_n = min(req_sp.penalty_last_n, kPenaltyWindowCap)`,
  `ver.set_history(hist_n > 0 ? d_hist : nullptr, hist_n)` - exact).
- **The invariant is stated in-tree** - `engines/qfn/include/strata/kernels/sampler.hpp:111-112` ("row t is
  exactly the history plain decode counts ... so drafting cannot change which tokens are penalised" - exact)
  and the `penalty_rows` definition at `:113-124` (row t = last h of tail+window[0..t], -1 front-padded).
- **Rejected drafts never enter `consumed`** - `generate.cpp:28170-28171` (accepted count `a`), `:28186`
  (`ver.commit(a + 1, err)`), `:28207` (`for (i = 0; i <= a; ++i) consumed.push_back(window[i])`); grep this
  run confirms exactly two `consumed.push_back` sites in the file (`:27818` prompt fill, `:28207`) and zero
  `consumed.clear/resize/erase/pop_back` - the report's claim, verified.
- **Bitmap is per-launch scratch** - `engines/qfn/src/kernels/cuda/sampler.cu:126-131` (`hlen = min(plen,
  history_len)`, tail-only read) and `:133-152` (`extern __shared__ penal_bits` filled per launch from the
  passed row; report's 130-152 cite exact at the bitmap block).
- **Head sampling reads the rebuilt buffer; draws are position-keyed** - `engines/qfn/src/core/verify.cpp:4051`
  (`sample_tokens_spec(..., hist_d_, hist_len_, ...)`) and `:4058` (`sample_tokens(..., hist_d_, hist_len_, ...)`)
  - both exact; `:4023-4025` ("Row t's draw is Philox(seed, pos0 + t) ... a rejected row's draw is discarded")
  and `:4034` (`sp.counter = (uint64_t) pos0`). The position-keying also closes the retry case: a rejected
  position is re-sampled at the same position, so the same uniform with the corrected history - a discarded
  draw cannot bias any kept output.
- **Recurrent state and drafter K/V roll to the accepted prefix** - `verify.cpp:5105-5113` (`commit_deferred`:
  "one prefix per slot: rejected draft rows must not enter the recurrent state", `c[0] = n`, positions only
  `j < n` - exact), `engines/qfn/include/strata/core/verify.hpp:13-18` (K/V past the prefix overwritten),
  `engines/qfn/src/core/mtp.cpp:2466-2468` (`#783 PR-i`: round runs to accepted row a, T = a + 1 - exact).
- **Coupled path re-stages from `consumed` every round** - `generate.cpp:28239-28240`
  (`mtp.set_draft_history(consumed.data(), consumed.size(), outv[a])` - exact), `mtp.cpp:844-848`
  (`coupled_hist_base` into `h_chist_ + (cap - h)` - exact), `sampler.hpp:78-89` (stage copies ring base each
  round; draft j reads `ring[cap + j - h, cap + j)` only).
- **Other drafters carry no penalty state** - `mtp.cpp:1549-1556` (default drafter greedy: `sp.greedy = true;
  sp.temperature = 0.0f; sample_tokens(..., nullptr, 0, sp, ...)` - exact); case-insensitive grep this run:
  **zero** hits for `penalty|sampler|SamplerParams|sample_tokens|hist` in `engines/qfn/src/core/dflash2.cpp`
  and `engines/qfn/src/core/dmtp.cpp` (the report's claim, verified including `hist`).
- **Batch + in-graph paths** - `verify.cpp:4907-4920` (`sample_rows` sets `sp.penalty_last_n = 0`, passes
  `nullptr, 0` history) and `:2913-2923` (in-graph pick greedy-only, sampling/penalty requests re-sampled
  host-side) - both as cited.
- **Existing off-card tests pin the arithmetic** - `engines/qfn/src/core/coupled_draft_test.cpp:8-9` (ring window
  == `penalty_rows` row, token for token) and `:94-103` (random cap/h/n_consumed/n_drafts sweep);
  `engines/qfn/src/kernels/sampler_parity.cpp` fixture 15 at `:1040-1072` (`penalty_rows` vs the plain
  definition, incl. the pre-0.1.19 single-row case) - read and confirmed, not run (see Tests below).

Companions (b) and (c): the report's scoping is right - (b) has no counterpart (no eagerly-sampled pending
token; the drafter proposes a chain, verify samples what it must) and (c)'s anchors are already tail-bounded
(`sampler.cu:126-131`, `penalty_rows` takes `min(h, avail)`); perf observation only, no code. Consistent with
the plan calling them "the perf halves".

## Brief checklist

- **Correctness bugs**: none - the diff is markdown only; no code, build file, or generated file touched.
- **Feature OFF unchanged**: trivially - nothing changed.
- **Locks / threads / stdout interleaving**: N/A (no code).
- **Generated file rule**: `serve/qfn_engine.py` untouched (diff name-status: one file) - the generator rule is moot.
- **Tests exercising the change**: no change, so none owed; the plan names no test module (see Tests below).
- **Paths outside the repo / secrets**: none in the diff. The report mentions the off-limits source path only
  as a disclosure of what it did NOT read; no secrets, no credentials.
- **Plan conformance**: static-audit shape exact - verdict, evidence with file:line, no code, no NOTICE.md
  credit, the card-test-owed shape recorded for the manager even though none is owed, open questions disclosed.
  The plan's copy-first step was deviated from **as disclosed** (REPORT:180-187): the upstream report was
  recovered from this repo's own history (`git show 0a22a7d0aa:REPORT-up-forks-1213.md`) into
  `scratch/REPORT-up-forks-1213.md` (gitignored, `.gitignore:22`); I confirmed the scratch copy contains the
  §3.3 I12 row and the §4 item-3 brief. Sound deviation - the run brief forbids reading outside the worktree.
- **Commit hygiene**: single commit, single named file, no Co-Authored-By / Claude-Session / Assisted-by lines.

## Tests run

NONE by me either: the run rule is "run ONLY the test modules the plan names" and the plan names none. The
coder ran none and disclosed that; the two CPU-only tests the verdict rests on
(`engines/qfn/src/core/coupled_draft_test.cpp`, `engines/qfn/src/kernels/sampler_parity.cpp` fixture 15) were
read, not run - acceptable for a static DOES-NOT-APPLY (no code changed for them to re-check), and both are
available to the manager if it wants belt-and-suspenders. **GPU left to the manager: none owed** - no code
changed, so there is nothing for a card to re-verify; the report's hypothetical penalised-drafting-on-vs-off
A/B shape (REPORT:152-159) stands as written, optional.

## Findings by severity

### Critical / Major / Minor

None.

### Nits

- **NIT-1** - `REPORT-check-mtp-sampler-reject.md:137-138` and commit `293c6ca6bc`'s message claim the report
  was "force-added past the shared `.git/info/exclude` that names `REPORT-*.md`". Contradicted this run:
  `git check-ignore -v REPORT-check-mtp-sampler-reject.md` matches no rule (rc=1); the shared exclude names
  `REVIEW-RESULT.md` at its line 42, not REPORT files. Cosmetic - the commit carries exactly the one file
  either way. (Same class as the prior review's NIT-3 on `c100aa6f7a`.)

### Info (for the manager, no action owed by this diff)

- **INFO-1** - Open question 2 re-verified real: `engines/qfn/src/core/verify.cpp:4907-4920` (`sample_rows`)
  sets `penalty_last_n = 0` for every non-greedy batch row, so a penalised `--batch` request runs
  penalty-free. Correctly scoped out as a different, pre-existing class; the report makes no wrongness claim.
  Worth a separate look by whoever owns batch sampling.
- **INFO-2** - The position-keyed Philox argument (verify.cpp:4023-4025/:4034) is stronger than the report
  states: it also makes the re-sample of a rejected position deterministic (same position, same uniform,
  corrected history), so even the discarded-draw path cannot leak bias into kept tokens.
- **INFO-3** - Open question 3 is the right invariant to preserve: the verdict is structural (rebuild-per-window
  from `consumed`), and a future move to incremental penalty history or a persistent sampler counter would
  re-open item (a). The invariant text at `sampler.hpp:111-112` is the doc to keep.

## Run disclosures

Read-only review: no code, build file, test or generated file edited; `serve/qfn_engine.py` untouched; the only
file written is this `REVIEW-RESULT.md`, committed by named-path force-add past the shared exclude that names it
(line 42, the house way); nothing else edited or committed; no attribution lines; no sub-agents; no questions
asked; relative paths only; never `cd`/`cd ..`/`git stash`/`pkill -f`/`pgrep -f`; scratch untouched by me;
`git add` named-path only (never `-A`); no GPU of any kind (no CUDA/HIP binary, no engine, no `nvidia-smi`);
the plan names no test module so none was run.