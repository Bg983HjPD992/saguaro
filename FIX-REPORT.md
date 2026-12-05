# FIX-REPORT — answers to REVIEW-RESULT.md (R2: Qwen4 restore / park / folder-cap, 1.2.14)

Base 179000b4d (the review's HEAD). Two commits fix the two FIX-FIRST findings; every observation is
left as the review classified it ("no action required") with the reason. Line numbers are at the
final HEAD (429cb9a61 + this report). No GPU was run or touched: no CUDA/HIP binary, no engine, no
nvidia-smi — CPU-only build and tests, GPU runs listed at the end for the manager.

## F1 — HIGH: eviction deletes the file being fetched — FIXED, commit 4a0150665

Changed `engines/qfn/include/strata/qwen35/session_folder.hpp` (the fix sketch's shape, as the review
asked: a small set of in-flight fetch names, taken under `mu`, skipped by both eviction loops; no
lock held across the read):

- New member `fetching` (session_folder.hpp:78): the names a read back is on.
- `Folder::fetch` (:222-248) registers the name under `mu` **before** `settle` — closing the window
  between the settle passing and the read starting as well — runs `SL::read` with no lock held (the
  writer and the serve loop's `push` are never blocked for seconds, per the review's constraint), and
  unregisters after the read returns.
- New `held_locked` (:289-296): a save is queued for the name (`q`, the old `queued_here` check,
  subsumed) or a read back is on it (`fetching`).
- Both eviction loops skip held names: the age loop (:374) and the cap/LRU loop (:388). Held files
  stay in `ents`, so `cap_locked`'s byte sum keeps counting them, as the review asked.
- Outcome: while a fetch is in flight the file cannot be dropped by either loop, so Mode A (remove
  before the `fopen` → the read fails, the restore fails, a healthy conversation is gone) and Mode B
  (remove after the `fopen` → the on-disk copy is destroyed mid-restore, re-created whole only at the
  session's next save) are both closed. On success the read still refreshes `used` (:245), so a
  just-restored file stops being "the oldest, the prime LRU victim".
- Both engine paths go through `Folder::fetch` (beside: q36_engine.cu:7984; inline: :7978), so both
  are covered by the one change. The engine-side `fetching` guard (q36_engine.cu:7971, checked at
  :7411 to defer the fetched file's turn saves) is unchanged — it protects the read's consistency,
  the folder-side hold protects the file's existence; they are complementary.

Regression test, as the review said one belongs (the suite covered cap eviction and Beside separately,
not the two together): `test_fetch_protected` in `engines/qfn/src/qwen35/q36_session_test.cpp`
(:530-634, +6 checks, 83 total):

- LRU subtest: with a fetch's name held, a new save pushes the folder over `max_files` — the LRU
  would be the held file, but the un-held one (b) goes, the held one (a) stays, and after the hold is
  released a reads back whole (same bytes, same tokens).
- Age subtest: a file past its age but held stays; once the hold is released the age loop takes it at
  the next save — the protection is the hold, not a hole (eviction still works).
- The test injects the held name into `Folder::fetching` directly (the members are public; the suite
  is white-box, cf. the `disk_space` injection in test_dir_cap_reeval) so the race is exercised
  deterministically instead of by timing.

Verified: `g++ -std=c++20 -O1 -Wall -I engines/qfn/include -pthread engines/qfn/src/qwen35/q36_session_test.cpp`
builds warning-clean; `scratch/q36_session_test.bin` → "all 83 checks passed" (logs:
scratch/test_out_f1.txt, rerun at the final HEAD scratch/test_out_final.txt). The folder's own log
lines show the intended behaviour: `deleted ... sess_why=lru` for the un-held file while the held one
survives and reads back; `deleted ... sess_why=age` only after the hold is released.

## F2 — LOW: QUIT loses a turn save deferred by the `fetching` guard — FIXED, commit 429cb9a61

Changed `engines/qfn/src/qwen35/q36_engine.cu`: `finish()` (:8502-8507) now calls `flush_saves()`
(:8504) **after** `pipe_drain()` — which can add entries, `finish_lane` pushing finished slots at
:7483 — and **before** `folder->stop(o.exit_s)`, exactly the review's fix sketch. By then `fetching`
is cleared (`fetch_beside` clears it at :8002 before `request()` returns, and `finish()` runs from
the run loop outside any request), so a save deferred at :7411-7413 during the fetch goes through
`save_turn` → `folder->push`, and `stop` writes it within --session-dir-exit-s. The failing sequence
(window during the fetch finishes slot 1's turn → deferred → the restoring request is cancelled
without a window → QUIT → `finish()` with `pending_saves` non-empty) now ends with the turn on disk
instead of RAM-only. Without --session-dir `save_turn` returns at :7799, so the call is a no-op.

Verification limit, stated plainly: q36_engine.cu is CUDA; this worktree has no nvcc on PATH and no
third_party/llama.cpp checkout (tools/qfn/build.sh refuses: "no llama.cpp checkout ... set
QFN_GGML_DIR"), so the engine could not be built here — the review leaves "the engine build itself
(tools/qfn/build.sh, nvcc)" to the manager, and this run does the same. The change is one line
calling an existing member of the same struct (`flush_saves` declared :7405, already called from
`window()` :7382-7402; `struct Serve` :6864-8627).

## Observations O1-O9 — not changed, per the review's own classification

The review records them "no action required; for the record"; none is a FIX-FIRST finding and the
review has no nit section (its verdict maps to F1+F2 only), so there was nothing cheap to fix beyond
the two findings. Why each was left:

- O1 (STOP during a Beside fetch waits for the fetch): by design, "QUIT ends the engine after the
  request in flight"; the old inline fetch blocked just as long. Changing it alters control semantics
  the review verified correct.
- O2 (pinned pool): verified correct (no stale K/V hazard); no change.
- O3 (pool RAM not in the budget): the review's note is conditional — "worth a line in TUNING.md **if
  the pool is ever defaulted off**"; it is not (default 2048 MiB). Left.
- O4 (`relieve_ram` only at admission): the budget already keeps back the worst case; the safety-net
  behaviour is as designed.
- O5 (a throwing `fetch` in the Beside thread): same outcome as the old inline path (the process
  ends uncaught); bad_alloc-only; no change.
- O6 (`par_copy` thread-creation throw): resource-exhaustion only; the destructor-terminates nuance
  is unchanged by this run's scope.
- O7 (`_Exit` after a `stop()` timeout): reviewed consistent — a partial record scans as damaged and
  is deleted, the folder stays consistent, queued-but-unwritten saves are reported skipped.
- O8 (the staging heartbeat's `stage_ms` equal to `ms`, q36_engine.cu:7992): considered and left —
  not purely cosmetic. `stage_ms` is parsed on the server side (engines/qfn/serve/server.py:1863-1868,
  `progress_read_ms = read_ms - stage_ms`, and the RDONE rate rule at :1871-1879), and on a *staging*
  heartbeat the elapsed time is exactly the K/V staging time, so the value is semantically right.
  Changing it needs the RHB/RDONE wire contract analysed server-side, and serve/qfn_engine.py is
  generated from server.py (never edited by hand). The review classified it no-action.
- O9 (out-of-repo default paths in the operational tools): all overridable (--work/--out,
  --llama-bin), none on an engine or serve path, no secrets.

Corrections C1-C3 were folded into REVIEW-RESULT.md by the reviewer; there is no code action for them.

## Verification summary

- CPU suite `q36_session_test`: **83/83 checks pass at the final HEAD** (77/77 at 179000b4d per the
  review; +6 from `test_fetch_protected`). Built and run CPU-only with the review's command; output
  under scratch/ (test_out_f1.txt, test_out_final.txt; build log scratch/build_f1.txt). The suite is
  the plan's/review's own CPU verification for exactly these files; no other test module was run.
- First draft of the new test hung (it forgot `Folder::open()`, so no writer thread existed); fixed
  before committing — the committed test is the fixed one.

## GPU runs left to the manager (none performed here)

- `tools/qwen4/restore_check.py` (items beside / ram / alone) — the card check for these very
  changes; note its `--ram-ms` threshold is pool-dependent (O3).
- `tools/qwen4/readpipe_check.py` — the pipelined read the Beside windows run beside.
- `tools/qwen4/saves_check.py` — the save/park baseline restore_check builds on.
- The engine build itself (`tools/qfn/build.sh`, nvcc — needs a CUDA toolkit and a
  third_party/llama.cpp checkout) and any `--serve` engine run; the F2 one-liner is unbuilt here.
- Optionally, a restore-under-cap-pressure scenario on a card (F1's preconditions): the race's
  interleaving is now covered deterministically by the CPU unit test, so this is belt-and-braces.

## Commits

- 4a0150665 — F1: the folder's eviction leaves a conversation being read back alone (+ the regression test).
- 429cb9a61 — F2: finish() drains the saves a window deferred while a fetch went on.
- this report — `git add -f`: FIX-REPORT.md matches a `.git/info/exclude` pattern (like REVIEW-RESULT.md),
  so it is committed against the exclude, as instructed.