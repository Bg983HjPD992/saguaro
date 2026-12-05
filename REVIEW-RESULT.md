# REVIEW-RESULT — F10 parallel restores (QFN engine)

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff 991ae1136a791b13e432ee4ade8fcebecf9eefe6..HEAD` (commits ed1e2e978, 0ab190777, 7d4be4cae,
a2c8f9e6b) against PLAN-f10-parallel-restores.md and REPORT-f10.md (identical to REPORT-f10-parallel-restores.md).
No code edited. Files in the diff: engines/qfn/include/strata/core/session_dir.hpp,
engines/qfn/src/core/session_dir.cpp, engines/qfn/src/core/session_dir_test.cpp,
engines/qfn/src/program/generate.cpp, tools/qwen4/restore_check.py, REPORT-f10.md.

The design is sound and carefully built: the pool runs fetch()'s own body (one implementation, two callers), the
take is an exact-ids match with inline fallback on every miss, locks are never nested or held across a read, the
stdin-reader lifetime is handled explicitly, and the feature-OFF paths are unchanged. The findings below are two
narrow-but-real defects (M1 duplicate read, M2 orphaned in_ram image) plus waste in a corner configuration; none
breaks the restored state or the default configuration, and the fixes are small. M2 is the one to fix first.

## What I ran (CPU only — no GPU, no engine, no nvidia-smi)

- Rebuilt build-f10 with ninja (462 targets; generate.cpp.o recompiled — the committed tree's objects were stale by
  mtime): build OK, saguaro-qfn links. The only generate.cpp warning is the pre-existing unused variable at
  generate.cpp:16824 (same line in the base, 991ae1136, at 15827/16800) — see N3.
- CPU tests (TMPDIR kept inside the worktree), one at a time, all passing with the report's exact counts:
  session_dir_test 112, conversation_cache_test 4841, conversation_file_test 241, session_save_reclaim_test 124,
  session_log_test 73, park_policy_test 76.
- tools/check_hip_compat.py: pass. tools/check_pre75.py: pass (165 CUDA sources).
  tools/test_settings_doc.py: 5 of 6; the one error (test_qwen4_engine_reads_are_documented, FileNotFoundError on
  engines/qfn/src/qwen35/q36_engine.cu) is pre-existing — that file was removed in d9fb15b53, an ancestor of the
  base, and F10 touches neither the test nor that directory (verified: empty diff for both).
- Feature OFF: --session-dir off → sdir null, no pool, no prefetch, fetch site skipped (generate.cpp:21516) —
  unchanged. fetch_threads 0 → submit_fetch returns nullptr (session_dir.cpp:645-646), no fetcher threads started
  (session_dir.cpp:141-148), fetch() reads inline through fetch_run with the same logic and the same log strings
  (the "request: stopping the write..." text and the note's why="request" are byte-identical to the old fetch;
  session_dir.cpp:795-806, 842-843, 928). The inline path is behaviour-identical.
- Locks/threads/stdout: mu_ is never held across a file read (fetch_run unlocks at session_dir.cpp:890, relocks at
  899); the stdin reader never holds st->mu and the folder's mu_ at once (copies sdir under st->mu at
  generate.cpp:13479-13480, releases, then submit_fetch takes mu_ at session_dir.cpp:650); take_fetch_job /
  submit_fetch / fetch_jobs hold mu_ only for deque ops; the cv waits (session_dir.cpp:868, wait_write_locked at
  843) release mu_ while waiting; the destructor's settle loop (session_dir.cpp:68-73) cannot race a pool thread's
  settle (a popped job is out of fetch_jobs_ under the same lock). Server notes are one whole printf+fflush line
  per call under mu_ (generate.cpp:17008-17009), thread-safe stdio — no stdout line interleaving, no lock-order
  inversion (the stdout lock is never held while taking mu_).
- Generated file: serve/qfn_engine.py, engines/qfn/serve/server.py and tools/saguaro/extract_qfn_engine.py are all
  untouched in the diff — the report's "nothing to re-extract" (REPORT-f10.md:113-114) is correct. server.py's
  "read" formatter ignores sess_why (server.py:1194-1195), so sess_why=prefetch surfaces as the existing
  "reading N-token conversation back from disk" line — the report's claim (REPORT-f10.md:111-113) holds.
- No paths outside the repo introduced (restore_check.py's /data/llm/logs default work path is pre-existing and
  unchanged); no secrets.
- The tests really exercise the change: session_dir_test's F10 block covers the no-pool fallback, prefetch_ids
  parsing (GEN/BGEN/GENI/BGENI/slot-admit marks/malformed/int32 range), pool concurrency (max_inside ==
  fetch_threads via read_block), take/drop/claim ordering under a gated single reader, and settled-job retention.
  The "many" item is the end-to-end exercise (GPU — left to the manager, below).

## Findings (by severity)

### M2 (MEDIUM — data loss, narrow in the default config): an unclaimed settled in_ram (writer take-back) job can silently drop an evicted conversation

The pool's fetch_run can take an evicted-but-not-yet-written conversation back from the writer's queue — removing
it from jobs_ (session_dir.cpp:845) or stopping its running write (session_dir.cpp:843) — and for a prefetch job
this happens before the request arrives. That image is then the only remaining copy (the cache evicted it; the file
does not exist yet). The request consumes the job only if it reaches the fetch site and the take matches. It can
fail to:

- the request never reaches the fetch site: it is refused first (e.g. ERR bad request at generate.cpp:21156-21158 —
  max_new < 1 or malformed ids, which prefetch_ids accepts), or --prompt-cache 0 skips the whole fetch-site block
  (generate.cpp:21516), or the M1 in-flight miss (for an in_ram job that window is microseconds wide — the
  take-back has no I/O — so rare); or the take's cvec mismatches (want_cvec is true whenever the control vector is
  not loaded, generate.cpp:21326, while the job may carry cvec=false parsed from the line, generate.cpp:13485);
- the job settles unclaimed into fetch_ready_ (session_dir.cpp:727-729), where the 32-job ready-cap evicts the
  oldest (session_dir.cpp:728) or the destructor drops it (session_dir.cpp:73). A later request takes it only on an
  exact ids+cvec match (session_dir.cpp:671-673) — a returning conversation's next turn has different (longer)
  ids, so an orphaned in_ram job is effectively never consumed.

The old build could not lose this: the take-back only ever happened at the fetch site, where the request either
used the image or put it into the cache (generate.cpp:21610-21612); a refused request never triggered a take-back,
so the write completed and the file persisted. With the interrupted-write variant (session_dir.cpp:843) a partial
file can also be left behind, dropped as "unreadable" on a later scan.

Reachability: in the default configuration the loss is a narrow race (the in-flight window is microseconds, and the
refusal paths are rare). With --prompt-cache 0 + --session-dir it is systematic (no job is ever taken, so every
pre-read take-back is lost) — but in that configuration session-dir reads were already dead before F10 (the fetch
site is gated on prompt_cache > 0), so the folder was write-only; F10 regresses it from "persisted, never read" to
"silently lost". Fix before any --prompt-cache 0 + --session-dir deployment, and soon after in general.

Fix direction (small): disable the mem/take-back path for prefetch jobs — a flag on fetch_run so a "prefetch" run
only reads files and leaves take-backs to the fetch site exactly as before. That also removes M3's worst effect.

### M1 (MEDIUM — perf/design): take_fetch_job cannot see a job a pool thread has already popped, so the first request of a burst can duplicate its read

take_fetch_job searches only fetch_ready_ (settled) and fetch_jobs_ (queued, not yet popped)
(session_dir.cpp:669-700). A job a pool thread has popped and is reading (fetch_loop pops it under mu_ at
session_dir.cpp:712-714, then reads off the lock) is in neither, so the take returns nullptr and the request falls
back to the inline fetch (generate.cpp:21528-21541). The inline fetch_run then waits out the pool's read of the
same file (entry State::loading, session_dir.cpp:867-874) and re-reads the file afterwards
(session_dir.cpp:888-898) — a duplicate full read.

This is not a narrow race in the target scenario. The reader pushes the line and notifies before it submits the job
(generate.cpp:13481-13485), and prefetch_ids' parse (a full substr copy of the ids plus a per-token substr —
session_dir.cpp:766-791) is heavier than the serve loop's parse_i64_list (generate.cpp:21156), so with an idle
serve loop the fetch site is usually reached around the time the job is submitted/popped. Two outcomes:

- serve loop reaches the fetch site first (job not yet submitted — the likely case): the inline read serves the
  request (latency unaffected), then the pool's job re-reads the same file in the background and settles it
  unclaimed into fetch_ready_ — a wasted read of a possibly huge conversation plus an orphaned image holding a
  mapping until it is taken or the ready-cap evicts it;
- pool pops first (minority): the take misses, the inline fetch waits for the pool's read and then re-reads — that
  request's latency doubles and the serve loop is blocked behind the duplicate read, so the requests queued behind
  it wait too.

Consequences for the report: the expected "6 of 6 reads with sess_why=prefetch" (REPORT-f10.md:180) will not hold
on a passing new-build run — the inline fallback emits sess_why=request — and the report's failure diagnostic
("check the engine log for sess_why=request reads (a job whose ids never matched ...)", REPORT-f10.md:181-183)
misattributes the common cause: the job was in flight or not yet submitted, not unmatched. The "many" item's ratio
still passes (the duplicate reads inflate the denominator, read_secs), and the restored state is always correct.

Fix direction: make in-flight jobs visible to the take (track them so the request can claim and wait), or have the
inline fetch, after waiting out the loading state, reuse a settled matching job from fetch_ready_ instead of
re-reading. Submitting the job before pushing the line would shrink the race but not the in-flight window, which
for a disk file is the whole read.

### M3 (LOW-MEDIUM — waste): the reader pre-reads even when the fetch site can never take the job

The reader submits for every text line whenever the folder exists (generate.cpp:13484-13485; the prefetch flag is
set whenever --session-dir is on, generate.cpp:17020-17024), but the fetch site consumes jobs only when
o.prompt_cache > 0 (generate.cpp:21516), and the reader has no knowledge of prompt_cache. With --prompt-cache 0 +
--session-dir every returning file is read by the pool and never taken: wasted NVMe reads, up to 32 settled images
held (session_dir.cpp:642, 727-729), ready-cap churn, and it feeds M2's loss systematically. Fix: pass the flag
through (StdinShared or an Options switch) and gate the submit on it.

### N1 (NIT): the read log line mislabels pool reads

session_dir.cpp:923 logs "read %zu tokens for this request in %.1f s" for prefetch reads too; the sess_event note
correctly carries sess_why=prefetch (session_dir.cpp:928). Cosmetic, but it misleads anyone grepping the log.

### N2 (NIT): test coverage gaps

No CPU test for the queue-cap (32) / ready-cap (32) eviction (session_dir.cpp:656-660, 728), the destructor's
settle-and-drop (session_dir.cpp:71-73), the in_ram take-back through the pool (session_dir.cpp:839-863), the
RAM-deferral fallback through a job (session_dir.cpp:906-913), or the M1 in-flight interleaving. The plan asked for
"CPU tests ... for the queue/pool ordering" (PLAN-f10-parallel-restores.md:20) — ordering is covered
(session_dir_test d7/d8); the caps and lifetime are not.

### N3 (NIT): report inaccuracies

- REPORT-f10.md:140-141 "none in generate.cpp" (warnings): a from-scratch recompile shows the pre-existing
  unused-variable warning at generate.cpp:16824 (present in the base too). Not an F10 regression — the coder's
  build simply did not recompile generate.cpp.o — but the claim is not accurate.
- Line citations drift: req_cvec is at generate.cpp:21067/21107; the report cites 21031/21071
  (REPORT-f10.md:64, 79).
- session_dir.hpp:185 says fetch_jobs() is for "the log line, and the tests", but no log line in generate.cpp uses
  it (tests only).

### O1 (OBSERVATION): a pre-read sees the folder as of line-arrival

A conversation parked deeper between submit and take restores a shallower context than the old inline fetch would
have (and a file deleted in the meantime is still usable from the job's image). The "same bytes" contract
(session_dir.hpp:53-54, REPORT-f10.md:76-92) holds only while the folder is static; the "many" scenario (files all
written before the restart) is unaffected, and --compare covers the observable case. Inherent to any prefetch
design — noted, not a defect.

### O2 (OBSERVATION): error-path lifetime, as disclosed

An engine that leaves by an error path before the shutdown block (generate.cpp:25663) may run SessionDir's
destructor (joining the pool) on the detached reader thread during process exit — disclosed at REPORT-f10.md:102-104
and harmless at exit. The normal shutdown path is sound: the shutdown clears the reader's copy first
(generate.cpp:25667-25671) and the serve thread holds sdir through the exit save (up to --session-dir-exit-s), so
the reader's microsecond-wide copy window always closes before the serve thread drops sdir — the destructor joins
on the serve thread, as the report claims.

## Plan / report conformance

- QFN-reference rule (PLAN-f10-parallel-restores.md:25-28): the report quotes the QFN functions/lines it ports from
  (fetch/fetch_run, the stdin reader, the VLEND precedent, narrow_sync) and the ones I checked land on the cited
  code. The reader pool is new machinery — QFN had no parallel-restore answer (that is the problem F10 solves) —
  and the report says so ("The design is QFN's own, extended", REPORT-f10.md:56).
- "Commit per step; tests green; no GPU runs" (PLAN-f10-parallel-restores.md:5): three code commits plus the report
  commit; CPU tests green (re-verified above); no GPU runs (I ran none either).
- fetch_threads = min(4, --batch), 4 with --batch off (PLAN:18 "min(4, slots)"; REPORT-f10.md:106-108):
  generate.cpp:17013 matches.
- The "many" item (PLAN:20-21): implemented in tools/qwen4/restore_check.py — per-conversation ctx source, time to
  context line, first token, read time/kind, the cards' idle seconds (nvidia-smi, every card under 10 %), and a
  window/total-read ratio that fails on serialized reads (~1.0) and passes under --many-ratio (0.75). The six
  answers go into answers.json as M<k>_next_disk_many for --compare. Attribution is sound (the six prompts differ
  by >= 997 tokens, the tolerance is 64; exp_tokens matches the files' saved counts exactly).

## GPU tests left to the manager (I ran none)

- tools/qwen4/restore_check.py --items many on the new build (build-f10/saguaro-qfn) and on the pre-F10 build, then
  --compare of the two answers.json (commands at REPORT-f10.md:159-176). Expected per the report: 6/6
  ctx_source=disk, ratio < 0.75, cards' idle seconds down from the reference's 249-of-368 s; on the old build the
  item FAILs on the ratio by design and its answers are the --compare baseline.
- Note for the run: per M1, expect some sess_why=request read events even on a passing new-build run (the first
  request's inline fallback / duplicate read) — do not read them as "ids never matched".