# REPORT-port-ple-reader-lock

Plan: ./PLAN-port-ple-reader-lock.md - port basalt cce2964d (REPORT-up-basalt-1207.md top-10 item 1): the PLE
reader's worker submits its reads OUTSIDE its lock and collect spins briefly before sleeping - the captured
stall E's path (decode waiting in PleReader::collect). Base: saguaro/dev (ec20e9978), per the plan; this
worktree's branch saguaro/q1-port-ple-reader-lock. No GPU was used and none is owed off-card: no CUDA/HIP
binary, no engine run, no nvidia-smi; the card gates are the manager's list below. This report is committed
alone (force-added past the shared REPORT-*.md exclude, the house way) per the run's operator instruction -
the plan's "never commit REPORT/PLAN files" line yields to it, the precedence the bl5 and int-135 reviews
already recorded; the PLAN file stays uncommitted.

## What changed

The port, in four commits on top of ec20e9978 (named-path, no attribution trailers; credit in NOTICE.md and
the commit bodies):

- 4b75327af - engines/qfn/src/ngram/ple_reader.cpp + the new engines/qfn/include/strata/core/spin_wait.hpp:
  1. The worker submits outside its lock. `pump()` is replaced by `submit_queued(std::unique_lock&)`: it
     moves queued jobs into free slots under `mu`, unlocks, calls `file.submit` for each (our `j.length` - a
     row straddling a page boundary is one read of up to 2*PAGE, our slab is 2*PAGE per slot), relocks, and
     accounts the batch (last_read_us as the max of the batch's issued stamps - the old loop's last-wins over
     an ascending batch is the same value; the per-read submit times into stats.submit_us and stats.reads for
     the ok non-keep-alive jobs; a keep-alive that cannot go out turns the keep-alive off; a row read that
     cannot go out clears its uses, releases its ticket's pending and returns its slot, the rest of the batch
     stays unsent and is accounted the same way). The submit error goes to a local `serr` and is copied into
     `m.error` under the lock at the end - the old pump wrote it straight into `m.error`, which is only safe
     because the old pump held the lock across it. On a row failure: error set, `cancel_queued()`,
     `signal_done()`. The worker loop calls `submit_queued(lk)` at the top of each pass (`if (error.empty())`),
     so an `issue` or `collect` never waits out the submissions.
  2. Collect spins before it sleeps. A `done_gen` atomic is bumped by `signal_done()` - which replaces every
     `cv_done.notify_all()` - at each site the worker signals (after the release_delayed pass, the error
     branch, the !busy branch, after process, and submit_queued's row-failure path), and `collect`'s threaded
     branch now checks its `done` predicate, then spins on `done_gen` for up to COLLECT_SPIN_US = 2000 us
     (lock released while spinning; the spin itself is the new strata/core/spin_wait.hpp - basalt's SpinWait:
     a pause for the first 50 us, then a yield on every check; the x86/aarch64 relax hints follow this tree's
     host_gate_spin), then falls into the unchanged `cv_done.wait(lk, done)`. "so a decode window's rows are
     taken on the same core as soon as they land" (the commit's words).
  3. `finish()` no longer pumps (both its return sites are `return true`, as upstream) - in worker mode the
     loop submits at the top of its next pass. Our tree's caller-thread mode (io_thread false) has no worker
     loop, so its submission moved to the two places that drive it: `issue()` runs `submit_queued` under the
     (uncontended, single-caller) lock, and `drain()` submits the slots the batch's completions freed after
     `process`, guarded by `!threaded && error.empty()` - the old finish-pump's role, one batch later, so the
     next drain blocks on reads already out.
  4. The Impl's THREADING comment carries upstream's added sentences (mu guards `done_gen` too; the worker
     holds mu only for bookkeeping; a slot belongs to the worker until it returns it).
- 0544b7d76 - engines/qfn/src/ngram/ple_reader_concurrency_test.cpp (new) + engines/qfn/CMakeLists.txt:
  upstream's companion test, ported: several issuing and collecting threads (up to three tickets each,
  window-shaped 1..8 tokens and prompt-shaped 64..191, collected in random order) against the worker, with
  the keep-alive on and injected delays of 300 us and 4 ms (below and above the 2 ms spin) at max_inflight 8
  and 256 with the row cache off and at 16384 rows; a window read as one request, per token and per row must
  be the same bytes; every ticket id handed out once, collected exactly once; close() with tickets in flight
  (20 ms delays, nobody collecting) returns within 5 s and the reader reopens and serves. Adaptations: our
  open()'s io_thread flag (the test runs the worker path, true), --dir (the house harness option; default the
  system temp dir as upstream), the table file named for this test and removed after. The assertions are
  counters and generous bounds, not latencies - the bs1p4 review's MEDIUM-1 lesson. CMake: the
  host_pressure_test pattern (the reader's two sources compiled into the target, Threads), ctest
  ple_reader_concurrency, TIMEOUT 300.
- fb855b3ae - NOTICE.md: the basalt paragraph (MIT, Copyright (c) 2026 Jesús Gulfo - the accent as basalt's
  own LICENSE spells it, per the bs1p1 nit; commit cce2964d), the tree's first - bs1p4's paragraph for
  ce7c648a is on the unmerged branch.
- abc5ab54c - scratch/ple-reader-lock/run.sh (added with -f, the house way for scratch card scripts; mode
  644): the manager's card-window script - `ab` (BIN_BEFORE BIN_AFTER MODEL CONFIG PORT): per repetition
  (REPEATS, default 2) with the arms alternating, one engine run each on PROMPT_TOK with --ple-io direct
  forced (the port's path; the config's own --ple-io is dropped - ram/mmap never reach PleReader), MAXNEW
  tokens; prints decode/prefill tok/s + TTFT per run and the verdict - identical greedy tokens across every
  run of both arms (exit 2 on a difference) plus the per-arm tok/s figures. `host`: the three CPU gates one
  at a time from HOST_BUILD via ctest, with the :522-flake note. `dry`: prints everything, runs nothing. The
  config JSON is read-only (its args filtered as card-burst-price's are, plus --ple-io), its "env" not
  applied (ENVS instead); the production port is refused, an occupied port stops a real run, the engine runs
  with --session-dir under OUT and without --expert-profile-save, and nothing of its own persists outside
  OUT.

Upstream's commit itself (cce2964d6f322b20a227d64ed45228ebff312efe, yehya, 2026-12-05): "the worker held the
reader's mutex while queueing every page read ... It now moves queued jobs into slots under the lock and
submits them without it. collect spins on a completion counter for up to 2 ms before it sleeps on the
condition variable ... Rows, tickets and statistics are unchanged." The full diff and the before/after files
are kept under scratch/ple-reader-lock/ (upstream-cce2964d.diff, upstream_ple_reader_before/after.cpp).

Adaptations beyond the mechanical (the survey's note: "our slab is 2*PAGE per slot with every job one page
and our DirectFile's submit/wait differ from theirs, so this is a re-port of the idea, not a cherry-pick"):
our jobs carry their own length and submit_queued submits j.length; our caller-thread mode (which basalt's
does not have) keeps one submission path - submit_queued everywhere - with drain()/issue() driving it in
caller mode; the upstream early-wait unwind (their wait may end early with reads in flight) has no
counterpart here because our DirectFile::wait blocks until a completion and never returns negative
(direct_file.cpp), so none was added (the bs1p4 review found the same dead-on-POSIX branch in their port);
the spin's relax hint follows host_gate_spin rather than basalt's compiler.hpp cpu_relax.

## The switch decision

No switch: the change touches no arithmetic - no row byte, no cache content, no counter value changes (the
identity proof below), only when submissions happen relative to the lock and when a waiting collect wakes.
Per the plan: "behind a switch default OFF if it changes numerics, else ON only if bit-identical (prove with
the repo's exact tests)" - it is bit-identical, proven below, so it is ON unconditionally, as upstream has
it. (stats.wait_us now spans the spin that replaced the sleep - a timing field like read_us/submit_us, not
an output; upstream's collect accounts it the same way.)

## Tests run and results

All CPU-only, all at nice -n 19, built into a NEW dir scratch/build-ple-reader-lock with g++ 14.2.0
(Debian) -O2 -std=c++20 -pthread -Wall -Wextra -I engines/qfn/include - the sources the CMake targets
compile (the CMake route itself needs nvcc, absent on this box - the bs1p4 precedent). Zero warnings from
every built source, pre- and post-port. Tables and logs under scratch/build-ple-reader-lock/ (ignored).

- ple_reader_test --selftest (the repo's exact module; ctest ple_reader_selftest), pre-port and post-port,
  four runs across the day:
  - pre run A: row_bytes=90 OK; row_bytes=110 FAILED - the pre-existing :522 block ("a 3 ms injected delay
    must be observed"; `late_injected > 0`, "no read was held back") - 1 FAIL.
  - post run: row_bytes=90 FAILED on :522 (2 FAILs, both io modes); row_bytes=110's FAILED label is the
    pre-existing g_fail carryover between the two row-size runs (the bs1p4 review's nit - 0 new FAILs).
  - paired run (pre immediately followed by post, same --dir): pre rc=0 (both sizes OK, 0 FAIL); post
    rc=1 (row_bytes=90 OK; row_bytes=110 FAILED - 1 FAIL on :522, one io mode).
  - Everything else passed in every run: the formats round trip, the prefetched-key reuse, the table under
    concurrent use (9 configurations), the shared-table prompt/decode/single-gather block, the straddle /
    dedup / edges / bulk / two-tickets / keep-alive / caller-thread blocks, and both row sizes' byte checks.
  - The :522 failure is the bs1p4 review's MEDIUM-1 class exactly: the assertion holds a read back only if
    it COMPLETES within delay_us (3 ms) of its issue, so on this loaded box - where the disk's latency sits
    at the 3 ms mark - it fails as a false negative whenever the disk is slow at that moment, on the base
    reader as much as on the port. It failed on the pre-port reader in two of three runs; the port does not
    touch the injection path (process/release_delayed/finish's latency counting and the issued_us stamp are
    unchanged).
- The :522 question settled with a focused discriminator (scratch/ple-reader-lock/inject.cpp - the :522
  block's scenario repeated: 3 ms injection, 16 seeded rows, bytes checked, late_injected counted, both io
  modes), old reader vs new, same conditions:
  - sequential rounds (old's 8 iterations, then new's): old held 201 then 223 of 256 possible, new 113 then
    146 - old first in both rounds, so the ordering confounds the comparison (the disk state drifts within a
    round; the elapsed lines show worker preemption spikes to 26-70 ms on both binaries).
  - strict alternation (old and new one after the other, 8 pairs x 2 iterations x 2 modes, max 512 held
    each): old 420, new 382 - and the per-pair differences run both ways (new higher in pairs 3, 4 and 7;
    pair totals swing 21..64 within each binary). No systematic difference: the held count is the disk's
    latency lottery, identical for both readers. Every iteration's bytes were exact on both binaries.
- The exactness proof (scratch/ple-reader-lock/identity.cpp - one deterministic workload: 200 decode-shaped
  16-row tickets, 64 straddling rows, the dedup/edges ticket, a 20000-row bulk ticket, two tickets in
  flight collected in reverse order; fixed seed; every collected byte and every deterministic stat printed -
  requests, cache_hits, dedup_rows, reads, bytes, late_injected, keepalive_reads, cache size/capacity; the
  pre-port reader from git HEAD, byte-identical, verified by sha256): 16/16 configurations
  (row_bytes 90/110 x caller/worker x cache 0/4096 x inflight 1/8) BYTE-IDENTICAL between the two readers -
  2102274/2102282 bytes (rb=90) and 2568413/2568421 bytes (rb=110) each, rc=0 both, 0 diffs. This is the
  plan's "prove bit-identical" evidence, stronger than the selftest alone: rows, cache behaviour and every
  deterministic counter match exactly, in both io modes.
- ple_reader_concurrency_test (the ported companion; built standalone, run twice): row_bytes=90 OK (200
  tickets) and 176 OK (856) on the first run; 786 OK and 2353 OK on the second (the counts follow the disk's
  throughput; the invariants - issued == collected, bytes exact vs the single-row reads and the table, ids
  unique, no double collect, close-with-tickets-in-flight under 5 s, reopen serves - held every run). rc=0
  both runs. The 4 ms-delay hammer exercises the collect spin's sleep path; the undelayed hammers exercise
  the spin's wake path.
- ple_reader_stress_test (the repo's heavy concurrency module - several clients, inflight 1/2/3/64, injected
  delays, keep-alive, late-writer re-checks, the failed-read path; ctest ple_reader_stress): "ple_reader
  stress: OK", rc=0 - the module's own header line: 7 tables x 15 configurations (12 threaded + 3 caller),
  0.3 s each, plus the error path.
- scratch/ple-reader-lock/run.sh: bash -n clean; the dry run prints the 4 expected engine commands (2 reps x
  2 arms, alternating, --ple-io direct forced, the config's replaced args dropped and the rest passed) and
  the 3 ctest commands with a synthetic config, and writes nothing; the usage/error paths exercised (no
  args, unknown mode, the production port refused, MAXNEW/REPEATS validation, missing config, host mode
  without HOST_BUILD). The ab half was NEVER run here (it loads a model on a card).

Not run, and why: the full engines/qfn CUDA build and `ctest -R ple_reader` (no nvcc on this box - the
manager's build-gate form, list item 1); every GPU/engine run (the run rules); ple_reader_test --gguf
SHARD2 (the 26.8 GiB artifact lives outside the worktree - list item 3).

## The manager's GPU list

1. The full engines/qfn CUDA build (needs nvcc) plus the three reader gates via ctest - the build-gate form
   of what ran off-card: ple_reader_selftest, ple_reader_concurrency (new), ple_reader_stress - run QUIET
   (run.sh host does them one at a time): the selftest's :522 injected-delay block is a disk-latency
   assertion (the bs1p4 review's MEDIUM-1) and goes false-negative red under load - a red there on a loaded
   box is the flake, not the port (the run.sh host warning says so; the exactness is proven off-card above).
2. The on-card decode A/B - the latency figure the port exists for (stall E: decode waiting in
   PleReader::collect): scratch/ple-reader-lock/run.sh ab on mangonel (CUDA) - BIN_BEFORE from saguaro/dev
   (ec20e9978), BIN_AFTER from this branch, PROMPT_TOK from the manager's prompt set, MAXNEW as wanted;
   the verdict is exact tokens across both arms (exit 2 on any difference - the port's exactness claim
   falsified) and the before/after decode tok/s. REPEATS 2 alternates the arms to cancel drift; each run
   reloads the model, so a card window pays the load per run.
3. The real-table check: ple_reader_test --gguf SHARD2 (Direct vs Mmap bit-identity on the 26.8 GiB IQ4_NL
   artifact, with and without --tokens) - the artifact is outside this worktree.
4. Optionally: an on-card decode with the SSD keep-alive on (SAGUARO_SSD_KEEPALIVE's default) - the port
   touches the worker's submission path the keep-alive reads ride - and the frozen-corpus ngram-io
   remeasure (bench/results/2026-09-23-ngram-io style) for the row-cache/straddle stats.

## Open questions

1. The bs1p4 merge (the survey's open question 5, now concrete): this port is based on saguaro/dev per the
   plan, but bs1p4's ple_reader.cpp changes (saguaro/q1-bs1p4-ple-reader / saguaro/int-135, unmerged into
   dev) rewrite the same worker_loop/finish/collect region - per-page slicing, the nap-until-due worker wait,
   the early-wait unwind. The two changes are orthogonal in intent (bs1p4: how rows are planned and how the
   worker waits on injected delays; this: where submission happens and how collect wakes), and this port's
   `return true` in finish() already subsumes bs1p4's pump removal there, but bs1p4's nap replaces the
   `const int timeout = delayed.empty() ? -1 : 0;` line this port keeps as-is. Whoever merges bs1p4/int-135
   with dev re-derives the combination (NOTICE.md's both-sides conflict resolves keeping both paragraphs,
   the 2a1bfff15/a977b5b92 way); the merged reader owes a selftest + concurrency re-run on a card.
2. The :522 flake itself stays as it is: the plan did not ask for hardening, and the bs1p4 review's
   "harden or re-run quiet" leaves the choice open. The quiet re-run (list item 1) covers it; hardening
   (a counter-only form, or a delay above the box's disk latency) would be its own task.
3. One behavioural nuance the port inherits from upstream, disclosed: a slot freed by a release_delayed pass
   no longer picks up queued jobs inside finish() (the old pump did) - the worker submits them at the top of
   its next pass. With delayed completions still held the pass is immediate (the worker polls at timeout 0);
   with none held it waits for the next in-flight completion (bounded by SSD latency; issue()'s wake packet
   covers newly queued work). Upstream ships exactly this shape and their concurrency test (4 ms delays,
   keep-alive) plus our stress and concurrency modules pass over it; if the card A/B (item 2) ever shows a
   regression on the delayed-injection path, this is the site.
4. The survey's item-1 gate named "the bs1p4 selftest extended with the concurrency blocks" - bs1p4 is not
   in dev, so the concurrency coverage here is upstream's standalone companion test (ported, item above);
   after a bs1p4 merge, the combined selftest is the module to re-run (list item 1 covers the trio).
5. Upstream's own commit carries a Co-Authored-By trailer (theirs); our commits carry none per the house
   rule - the credit lives in NOTICE.md and the commit bodies' prose, as the plan's "credit + license per
   the report's check; MIT/Apache with NOTICE" requires.

## Disclosures

- The plan's source clone (/data/llm/ref/basalt) is outside this worktree and was NOT touched (the run
  brief refuses it). The upstream commit was regenerated inside the worktree the way the survey itself did:
  `git fetch --depth=2` of cce2964d6f322b20a227d64ed45228ebff312efe from github.com/jesdga95/basalt into
  scratch/basalt (a network read into the worktree, not an out-of-worktree path); the full SHA, diff and
  before/after files are kept under scratch/ple-reader-lock/.
- One command was refused by the run rules and not retried: `cat /proc/loadavg` (outside the worktree). The
  box's load was not measured directly; the selftest/inject results above speak to the disk's state anyway.
- Nothing outside the worktree was read, listed or written. serve/qfn_engine.py is untouched (no server.py
  change, nothing owed to tools/saguaro/extract_qfn_engine.py). The four work commits touch only their
  named paths (ple_reader.cpp, spin_wait.hpp, ple_reader_concurrency_test.cpp, CMakeLists.txt, NOTICE.md,
  run.sh); this report is the only other file, force-added past the shared exclude per the operator
  instruction. The scratch evidence (old_ple_reader.cpp - sha256-verified equal to git HEAD's at port time -
  identity.cpp, inject.cpp, the upstream diff/extractions, the basalt fetch, the build dir and the run logs)
  stays uncommitted under scratch/, the bs1p4 way.