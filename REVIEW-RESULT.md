# REVIEW-RESULT-port-poly-stage-next

**VERDICT: MERGE-WITH-NITS** — the diff `ec20e9978..HEAD` is one commit (74f79c689) adding only
`REPORT-port-poly-stage-next.md` (+97, the sole file in `git diff --stat`); no engine, serve, docs or
test file changed, the tree is byte-identical to base apart from the report, and the report's
"NO CODE CHANGED — the item does not apply" verdict holds in every checkable particular I re-verified
against the tree at HEAD. Three nits, none blocking; no findings at any other severity.

## Scope re-verified

- `git diff ec20e9978..HEAD --stat`: 1 file, +97, `REPORT-port-poly-stage-next.md` only. `git status`
  clean, no stashes. Commit 74f79c689: named path, no attribution trailers (`git log --format="%(trailers)"`
  empty), PLAN-port-poly-stage-next.md left uncommitted. The REPORT is committed with `-f` past the
  shared exclude (verified: `git check-ignore -v` names it at the shared gitdir's info/exclude:42 —
  one disclosed metadata read, the file itself not opened) — the house pattern the sibling no-code
  verdicts recorded (591e41cda batchmtp-prefix, d3c483ae7 hip-gdn-scan), with the plan's
  "never commit REPORT/PLAN files" line yielding to the run's operator instruction; the plan's own
  stop-if-not-applicable clause is what the verdict rests on, not the commit.
- The report's provenance claims all check out:
  - `scratch/REPORT-up-poly-1207.md` is byte-identical to `git show 24c790e68:REPORT-up-poly-1207.md`
    (diff clean) — the recovery from this repo's history worked.
  - `837329d59` exists in the object database (`git cat-file -t` = commit); `scratch/837329d59.diff`
    is its 539-line diff, subject matches ("[Engine] poly: opt-in --stage-next: with the staging ring,
    a layer's call copies the next layer's experts").
  - `scratch/pr538.json`: state CLOSED, title matches the report's description, head commit
    `61c0ef9e546f7a0868f7f78d6e576298accf7589` — the report's "head 61c0ef9e5" claim exact;
    `scratch/pr538.diff` (233 lines) matches the engine/src/poly/engine.cpp + options + docs changes
    the report describes (next_gather/next_copy, two pinned buffers, the RX 5700 XT +12% numbers).
  - `scratch/` is gitignored (.gitignore:22), the artifacts untracked; no secrets in any committed
    file (the only path-like strings are repo-relative citations and the disclosed off-limits source
    paths in prose).

## The conditional, re-answered independently

Item 9 of the recovered survey (scratch/REPORT-up-poly-1207.md:164-175) is conditional — "Diff our
`FileExpertSource` upload path first — if HIP pins, the no-pinned case may not apply" — so the plan's
"answer that first ... stop if it does not apply" applies. The coder diffed the upload path; I
re-diffed it and the substance holds:

- **The gather-ahead mechanism PR 538 adds is already here as the `Stager`.** `struct Stager`
  (engines/qfn/src/prefill/prefill.cpp:606, header comment :601-605 verbatim as the report quotes:
  "the experts the arena could not pin ... are copied into pinned buffers by these threads, ahead of
  the launches ... ~15 s of a 32K prompt on IQ3_S"), a `kRing`-deep pinned host-buffer ring (default
  16, SAGUARO_STAGER_RING, :607/:635) filled by dedicated threads (SAGUARO_STAGER_THREADS, up to 32
  on the SSD profile, :1691-1711), with the launching thread waiting only when the stager is behind
  (`Stager::wait`, :753-756 — spin on the ready flag, then the DMA).
- **No CUDA/HIP gate**: the stager is constructed unconditionally in `Prefill::init`
  (:1688-1721, `if (!m.stager) { m.stager = std::make_unique<Stager>(); ...}`; the nearest preprocessor
  guards are :1601/:1608-1614, far above), and its buffers fall back to pageable when `cudaHostAlloc`
  is refused (:641-646, `pinned[i] = !force_pageable() && cudaHostAlloc(...) == cudaSuccess`, else
  the `pageable` vector).
- **The no-pinned case is real on HIP here** — the report is right that the conditional's escape
  clause ("if HIP pins") does NOT fire: engines/qfn/include/strata/core/expert_source.hpp:751-752
  documents "`pin = false` is ordinary pageable memory (the ROCm arm: large pinned allocations can
  fail there, and it is what the HIP measurements used)", and `FileExpertSource::pinned`
  (engines/qfn/src/core/expert_source.cpp:5050-5061) returns false for those. But the case is already
  covered: the small-chunk path routes every `m.src->pinned(l, e) == false` expert through the stager
  (prefill.cpp:5587-5604 builds the job list with `job_of`, :5622 `m.stager->wait(job_of[j])` then
  the DMA in `stage_one`), so PR 538's "the engine's thread made that copy itself" stall cannot
  arise.
- **The ring half (`837329d59`) is AH per the survey's own table** (scratch/REPORT-up-poly-1207.md:242
  "AH+**P9** ... prefill.cpp:225-290 pipelined"): the streamed ring (RING_MAX :217, ring_bytes/ring_slots
  through :325) plus `SAGUARO_PREFILL_STREAM_AHEAD` (default on, `stream_ahead_enabled()` :184-191).
- PR 538 targets the upstream `engine/src/poly/engine.cpp` (a different engine with different
  structures — Swap, moe_rows, plan_ahead); there is no verbatim landing site in this tree, and the
  capability it adds exists in our shape. "Nothing to port" is the correct reading of the plan.

Every file:line citation in the report verifies exactly (I re-grepped each): prefill.cpp:606, :601-605,
:753-756, :641-646, :1688-1721, :5587-5626, :217-325, :184-191; expert_source.hpp:748-752 (text at
:751-752); expert_source.cpp:5050-5061. No off-by-ones.

## Nits (non-blocking)

- **N1 — report's open question 2 understates the tree's cross-layer overlap.** REPORT:76-78 says
  "our stager is per-layer but runs ahead of the DMAs" and frames PR 538's extra cross-layer overlap as
  "a new feature built on our stager". On the DEFAULT streamed path (chunk >= stream_all_min(), 1024
  tokens; prefill.cpp:3929) that is not so: the chunk walk (:3969-4024) builds stager jobs for EVERY
  layer's unpinned experts (the `for l = LB..LE` loop, the `!m.src->pinned(l, e)` job push at
  :4011-4014) and starts the stager once for the whole chunk (:4024 `m.stager->start(std::move(js))`),
  with the per-layer `stage_one` consuming them (:5604) — that IS PR 538's cross-layer gather-ahead,
  chunk-wide rather than one-layer-ahead. The per-layer framing is true only of the small-chunk path
  (:5587). The error is conservative (it understates what the tree already has), sits in an open
  question, and changes nothing in the verdict — but the manager reading it should know the default
  path already does the cross-layer gather.
- **N2 — no card script.** The plan asks for `scratch/<task>/run.sh` for the manager, and the sibling
  no-code verdict (591e41cda) still shipped one. Here none exists (scratch/ holds only the research
  artifacts). Defensible — the plan's stop clause ended the task, there is no on-vs-off to grade, and
  the sibling's script existed because its audit had claims a card could check — but the report's own
  open question 1 (a HIP A/B, stager threads up vs `SAGUARO_STAGER_THREADS=1`, to confirm the +12% is
  already captured) has no script behind it. The manager can run that A/B ad hoc with the env knobs;
  nothing is owed for correctness since no code changed.
- **N3 — one unverifiable upstream detail.** REPORT:20-21 says PR 538 gathers "into two 64 MiB pinned
  buffers"; the saved PR diff sizes them to the layer's need (`next_pin_bytes_ < need`, pr538.diff:134)
  and describes them as "the size of the staging buffer" / "about 2x the staging buffer of RAM"
  (pr538.diff:11-14, :229) — the 64 MiB figure is model-dependent and not in the saved diff. Immaterial
  to the verdict (nothing is ported either way).

## Checks from the brief that do not engage

- **Correctness bugs / feature-OFF unchanged / locks / threads / stdout interleaving**: no code in the
  diff — all vacuous. (The Stager's own locking predates this task and is untouched.)
- **Generated file**: `serve/qfn_engine.py` untouched (not in the diff); the source+generator rule not
  engaged. (Note: `tools/saguaro/extract_qfn_engine.py` does not exist in this tree — the sibling
  commits record 3b064de7d as having made qfn_engine.py the source — so the rule would be moot anyway.)
- **Tests that really exercise the change**: no change, nothing to exercise. The plan names no test
  module for this task; none run here either (consistent with the coder's "none owed").
- **Paths outside the repo / secrets**: none in the committed file; the scratch artifacts are untracked
  and clean. The coder's one network operation (gh, public PR reads) is disclosed; I ran none.

## GPU tests left to the manager (none run here — no GPU, no engine, no nvidia-smi load)

Nothing is owed: the diff changes no code, so no host class is touched by a change. Per the plan's
12-07 rule, for the record — the stager itself runs on every class (no gate, prefill.cpp:1688), but
there is no on-vs-off to grade. The only optional run is the report's open question 1 confirmation A/B:
- RX 9070 XT gfx1201: prompt-speed A/B, `SAGUARO_STAGER_THREADS` unset (auto; 32 on the SSD profile)
  vs `=1`, exactness = token identity (expected identical — a speed-only knob), grade POS/NEU/NEG.
- T4 sm_75: same A/B optional; P40 sm_61 / Mac Metal: NOT APPLICABLE (no change to grade).

## Reviewer run

Read-only in-worktree; wrote and committed REVIEW-RESULT.md only (named path, `git add -f` past the
shared exclude that names it — the house way per aca74fd8c/f4f80f2d3), nothing else edited or
committed; relative paths only; no cd/git stash/pkill -f/pgrep -f; no sub-agents (every step done
myself, one request at a time); no test module named by the plan, none run; no GPU binary, engine or
nvidia-smi load; no network; temp work under scratch/ only (none needed beyond the coder's); one
disclosed metadata read (`git check-ignore -v` printed the shared gitdir's exclude path/line for
REVIEW-RESULT.md/REVIEW-BRIEF.md, the file itself not opened); no attribution lines on the commit.