# REPORT-port-basalt-memhold

Plan: ./PLAN-port-basalt-memhold.md - port basalt top-10 item 2, the **memory-hold hardening cluster**
(8935b540 + 203be122, PRs 1788/1269), onto this tree. Base: ec20e9978 (saguaro/dev, the 1.3.4 merge); branch
`saguaro/q1-port-basalt-memhold`; version stays 1.3.5-dev (nothing lands here as a release - the d38c6bec3 /
8233a8018 precedent: no 1.3.6 bump owed by a port task). The cited intake report was recovered from this repo's
git history (commit 4335a9de9) into scratch/REPORT-up-basalt-1207.md and read; the plan's /data/llm/ref clone is
off-limits, so the upstream source was regenerated in-worktree (scratch/basalt, a blobless clone - the one network
operation - plus scratch/8935b540.diff, scratch/203be122.diff and the two PR bodies via `gh pr view`). No GPU run,
no engine run, no nvidia-smi; serve/qfn_engine.py and serve/, engines/qfn/serve/ untouched (the generated-file rule
not engaged). This report is committed alone (force-added past the shared REPORT-*.md exclude, the house way: the
plan's line says never commit REPORT/PLAN files, the run brief says commit the report - the brief wins, per
4335a9de9 / d38c6bec3); the PLAN stays uncommitted past its own exclude.

## The applicability answer first (the plan's gate)

Item 2 is marked **PORT** in the intake report (not 'evaluate' / conditional), so this task does not stop - but the
four pieces are each answered against this base (ec20e9978), because they do not all land the same way:

1. **203be122 - "platform: raise the locked-memory limit when mlock stops and name the limit when the table stays
   unlocked" (Jesus, 12-07): APPLIES, PORTED.** This is the core. `lock_resident` becomes chunked (256 MiB), the
   first ENOMEM/EPERM raises the soft `RLIMIT_MEMLOCK` to the hard one and retries ("as other servers do"), and the
   failure note names the soft and hard limit, the bytes locked so far and the exact fix (`ulimit -l unlimited`,
   systemd `LimitMEMLOCK=infinity`, memlock in `/etc/security/limits.conf`). The report's own mapping pointed here:
   "engines/qfn/src/platform/memory.cpp:185-197's lock_resident is ONE mlock that names the limit but never raises
   it (memlock_limit_text at :168-177 - half of 203be122 already); src/platform/memory.cpp:64 ... is the plain
   'mlock failed (raise ulimit -l)' basalt started from". Both are now the hardened shape.

2. **8935b540 - "ngram: the table in RAM is held by the GPU driver, not by mlock" (Jesus, 12-07): its driver-hold
   mechanism DOES NOT MAP onto this tree; its benefit is delivered by 203be122 instead.** Upstream page-locks the
   n-gram table by `cudaHostRegister`-ing it with the driver (uncapped by `RLIMIT_MEMLOCK`), the **device gather
   reads the table through that registration**, and a table filled on base pages is collapsed into huge pages before
   the hold. Our Qwen4 PLE gather is a different design - the intake report's own B4 row: "Our QFN's PLE path is a
   different design - no PleTable ring; the gather is the mmap/page-fault path" (generate.cpp:741-743: "sixteen
   SEPARATE page faults into a 26.8 GB mapping"). The table is read by the **CPU** out of a file mapping; there is
   no device registration to read through, so the "device gather reads through the registration" half has no
   counterpart, and this tree has no `ram_load` module / `RamHold` seam for the hold to land on. What 8935b540
   buys us - a hold that survives a small `RLIMIT_MEMLOCK` - is what 203be122's raise-and-retry delivers (when the
   hard limit allows) plus the named fix (always). So the `--ple-io ram` table lock is routed through the hardened
   `lock_resident` (commit 2/4) rather than given a `cudaHostRegister` hold. The huge-page-collapse-before-hold also
   does not map (no `collapse_hugepages` here; our table is a file mapping, not anonymous THP). The full
   driver-registered hold is a GPU-dependent follow-up - open question 1.

3. **PR 1788 - "platform: a load that cannot pin its memory says how much commit was free" (Caupulican, MERGED):
   NO COUNTERPART here; not ported.** It moves basalt's `commit_headroom_note()` into the platform API and appends
   it to two messages ("no pinned memory for the file read staging ..." and inkling2's "cannot pin N MiB of RAM for
   the experts that leave the card"). This tree has neither `commit_headroom_note` nor those two messages (grepped:
   the only `mlock failed` strings are the DS4-engram variant and a saguaro.sh comment). It is also a different
   resource - the Windows **commit charge** (RAM + page file), not `RLIMIT_MEMLOCK` - so the concept is a cousin of
   203be122's named-limit note with nothing to attach to here. Idea only.

4. **PR 1269 - "core: page-lock parked conversations while they stay parked" (OPEN): a larger feature, out of this
   clean port's scope; a follow-up.** It adds a `HostRangeLock` (new src/core/host_range_lock.cpp),
   `ConversationCache::set_lock` / `enable_default_lock()` with a callable `ram_budget()` ceiling, and parks the
   tier's K/V page-locked. This tree has the conversation/park machinery (conversation_memory.cpp, park_policy.hpp,
   ram_giveback_policy.hpp) but none of those hooks, and the report's item-2 "OURS" mapping does not point at it
   (it is listed under F1 as part of the cluster). It is an open, feature-sized PR; porting it would redesign
   card-measured park machinery, not lift a hold fix. Open question 3.

So: 203be122 is ported exactly; 8935b540's portable essence (the hold) reaches the n-gram path through it; PR 1788
and PR 1269 do not apply to this base and are recorded as ideas / follow-ups.

## What changed (four commits, 22ae8f74c..247aee4c8)

- **22ae8f74c (1/4) - the core hardening, both trees.** `engines/qfn/src/platform/memory.cpp`: `lock_resident` and
  `lock_resident_ranges` now mlock in 256 MiB chunks; the first ENOMEM/EPERM raises the soft `RLIMIT_MEMLOCK` to the
  hard one (`raise_memlock_to_hard`) and retries the chunk; a stopped lock's note (`mlock_stop_note`) names the soft
  and hard limit, the bytes locked and the fix (`memlock_fix_note`), or the `strerror` for any other errno; the
  success note says "mlock, soft limit raised to the hard limit" when the raise fired. The old `memlock_limit_text`
  / `gib_text` helpers go with the note they fed. `src/platform/memory.cpp` (maya): `lock_resident` hardened the
  same way (it had no `lock_resident_ranges` and no limit-naming at all - the plainest shape). `<cerrno>` added.
- **2f7b77a02 (2/4) - the n-gram table lock routes through it.** `engines/qfn/src/kernels/ngram.cpp`'s POSIX
  `--ple-io ram` branch called `mlock` directly (the plain "mlock failed (raise ulimit -l)" the report says basalt
  started from); it now calls `strata::platform::lock_resident`, so the table gets the chunked lock, the raise and
  the named note. A partial lock stays locked (`close()`'s unmap releases it) - upstream's n-gram semantics (a
  refused/partial hold leaves `locked()` false and nothing to hand back); the Windows branch's give-back is
  unchanged. `locked()` still reports only a whole lock.
- **40d3eb9be (3/4) - the memlock tests, both trees.** `memlock_limit_cases` (basalt's, adapted to each namespace):
  a fork-based child locks 64 MiB under given soft/hard limits - "soft 8 MiB, hard unlimited" wants the raise to
  complete it; "soft and hard 8 MiB" wants it to stop with the limit and the fix named (the note must carry
  "ulimit -l" and "LimitMEMLOCK"); a child whose `setrlimit` the parent's own hard limit forbids exits 3 and the
  case is reported SKIPPED, not failed. The maya module runs them **before** its low-limit skip, so the raise path
  is exercised even where the 256 MiB main lock is skipped.
- **247aee4c8 (4/4) - NOTICE credit + the doc sync.** `NOTICE.md` names the port (jesdga95/basalt 203be122, MIT
  License, Copyright (c) 2026 Jesús Gulfo - the accent as basalt's own LICENSE spells it, the bs1p1 nit) and the
  files it touches. `docs/SETUP.md`'s and `docs/TROUBLESHOOTING.md`'s quotes of the engine's lock-failure line
  followed the new note (the old "mlock failed (raise ulimit -l): the limit it hit is ..." is gone from the code).
  `tools/test_setup_memlock.py`'s guard assertion (which asserted the old SETUP.md quote) is synced to the new text.

Files (9): engines/qfn/src/platform/memory.cpp, src/platform/memory.cpp, engines/qfn/src/kernels/ngram.cpp,
engines/qfn/src/platform/memory_test.cpp, src/platform/memory_test.cpp, NOTICE.md, docs/SETUP.md,
docs/TROUBLESHOOTING.md, tools/test_setup_memlock.py.

## Adaptations (how 203be122 maps onto this tree)

- Upstream's `lock_resident` carries a `LockProgress` parameter; ours does not (signature `lock_resident(void*,
  uint64_t)`), so the progress callback is dropped - the chunked/raise/note shape is otherwise upstream's.
- Upstream builds the note with `ostringstream`; this uses string concatenation (same text, no `<sstream>`).
- `engines/qfn` has a `lock_resident_ranges` upstream's diff does not show; it is hardened consistently (the same
  256 MiB chunking with the one raise across the regions), so the pinned arenas' hole-locking gets the same fix.
- Every caller of `lock_resident` / `lock_resident_ranges` (pinned.cu in both trees, expert_source.cpp, ngram.cpp)
  records `lr.locked_bytes` and appends `lr.note` - none parses the note - and the arenas' destructors unlock
  `locked_bytes`, so the new partial-lock semantics (a refusal leaves the exact locked size, `r.ok = off > 0`) are
  compatible with all of them (pinned.cu:673-675's own comment already expects a partial lock).
- The n-gram routing is the one place this tree diverges from a literal 8935b540 port: upstream holds the table with
  `cudaHostRegister`, this routes it through 203be122's `lock_resident` (the driver-hold does not map - see the
  applicability answer, piece 2).

## Tests run and their results (all CPU-only, nice -n 19, g++ 14.2, in a NEW dir under scratch/)

This box's `RLIMIT_MEMLOCK` is soft = hard = 8192 KiB (8 MiB) - exactly the systemd-default scenario the intake
report describes, which is why the raise-success path needs the probe below.

- **maya `platform_memory_test`** (built `g++ -std=c++20 -Wall -Wextra -O2` from the current sources, no CUDA - the
  module is pure CPU): **PASS, exit 0.** `memlock` case 2 (soft == hard 8 MiB, lock 64 MiB) stops with
  "mlock locked 0 of 64 MiB: the locked-memory limit is 8 MiB (hard 8 MiB); set it to at least 64 MiB plus the
  engine's other locks: `ulimit -l unlimited`, systemd LimitMEMLOCK=infinity, ..." (carries "ulimit -l" and
  "LimitMEMLOCK" as the case requires); case 1 (hard unlimited) **SKIPPED** (the parent's 8 MiB hard limit forbids
  the child setting hard = unlimited - the test's own exit-3 path). The 256 MiB main lock is **skipped** (8 MiB <
  256 MiB, the module's pre-existing low-limit skip), which now returns the memlock-case result.
- **QFN `platform_memory_test`**: **FAIL, exit 1 - environmental, not a regression.** The 256 MiB main lock cannot
  succeed under an 8 MiB hard limit. Verified against base: HEAD's version of the module (built from git history
  into scratch/port-basalt-memhold/head/) fails the same line - "mlock failed (raise ulimit -l): the limit it hit is
  8192 KiB, all 0.25 GiB stay pageable" - exit 1. The port changes the note (and attempts the raise, which the 8 MiB
  hard limit cannot satisfy); it does not change the pass/fail on this box. The memlock cases ran (case 1 SKIPPED,
  case 2 passed). The QFN module has no low-limit skip (unlike maya's); open question 4.
- **The raise-and-retry SUCCESS path** - not exercisable by the committed cases on this 8 MiB-hard box (case 1 needs
  hard = unlimited) - verified with a scratch probe (scratch/port-basalt-memhold/probe.cpp, linked against maya's
  hardened `lock_resident`): a child with soft 1 MiB / hard 8 MiB locks 4 MiB; the first mlock stops (4 > soft 1 MiB),
  the soft limit is raised to the hard one (allowed without privilege), the retry locks - **ok=1, locked=4 MiB, note
  "mlock, soft limit raised to the hard limit"; RAISE-PATH OK.** This is the path the manager's
  LimitMEMLOCK=infinity box exercises through case 1 and the main lock.
- **Syntax / strictness:** engines/qfn/src/platform/memory.cpp and src/platform/memory.cpp compile
  `-Wall -Wextra -Werror` clean; engines/qfn/src/kernels/ngram.cpp `-fsyntax-only` clean (g++, no CUDA - it is a
  pure-CPU file, so the routing needs no toolkit to check).
- **Card script** (scratch/port-basalt-memhold/run.sh): `bash -n` clean; the embedded python compiles
  (`py_compile`); the `cpu` half runs (builds both modules, runs them, prints the limits, and runs the QFN module
  under a lowered soft limit when the hard limit allows - SKIPPED here, correctly); `dry` and `usage` work. The
  `card` half (on-card --ple-io ram smoke via cardrun.py) is manager-only and was never run.
- Pre-existing, left alone: engines/qfn/src/platform/memory_test.cpp:158 (`int fail = !(...) | fail_keeps;`) emits
  `-Wparentheses` under -Wall -Wextra. It is in HEAD unchanged (not this port's), and the project builds without
  -Werror by default (SAGUARO_WERROR is opt-in), so it is tolerated; fixing it is out of scope.

No GPU was used: no CUDA/HIP binary (nvcc/hipcc are not on this box's PATH), no engine run, no nvidia-smi.

## The manager's GPU list (left to the manager; none run here)

1. **The real CUDA/HIP build** of both engines (the memory.cpp / ngram.cpp changes in the full build; this box has
   no nvcc, so the compile is unverified beyond the -fsyntax-only / -Werror checks above).
2. **The memory_test modules on a box with a higher or unlimited hard `RLIMIT_MEMLOCK`** (LimitMEMLOCK=infinity):
   there case 1 (raise-success) runs and the QFN module's 256 MiB main lock succeeds, exercising the full
   raise-and-retry end to end. The card script's `cpu` half runs the lowered-soft-limit gate there.
3. **The on-card `--ple-io ram` smoke** (the card script's `card` half): the engine loads with `--ple-io ram`, the
   PLE table's lock line reads "locked in RAM", and it answers.
4. **The same-tokens A/B** (a base build vs this port's build) under `--ple-io ram`: the exactness grade. This port
   moves no arithmetic - it is a hold mechanism - so the answers are bit-identical by construction; the A/B is the
   on-card proof of that (the plan's "ON only if bit-identical" is met by construction here, since no numerics
   change; no switch is warranted).

## License position

Basalt is MIT, "Copyright (c) 2026 Jesús Gulfo" (the intake report's license section; the accent as basalt's own
LICENSE spells it). 203be122 is a basalt commit by Jesús Gulfo, so it is port-OK with a NOTICE.md credit - added in
commit 4/4. Nothing under the Project Maya Attribution License or unlicensed was ported (PR 1788 / PR 1269 are
basalt's but are not ported; 8935b540's driver-hold is not ported). No Apache credit is owed (no NInfer-derived
piece is in this port).

## Open questions

1. **8935b540's full driver-registered hold** (`cudaHostRegister` on the n-gram table): is it worth adding for a
   deployment whose hard `RLIMIT_MEMLOCK` is genuinely low, where the table would otherwise stay pageable until the
   user raises the limit? It is GPU-dependent (cuda_runtime.h + a CUDA context in the lock path, turning the
   pure-CPU ngram.cpp into a GPU file), and because our gather is CPU-side the "device reads through the
   registration" benefit does not apply - only the cap-avoidance would. 203be122's raise + named fix covers the
   common case; the driver-hold is the belt-and-braces for a low hard limit. A manager / follow-up decision.
2. **The two remaining raw-mlock sites** do not go through the hardened `lock_resident`: src/ds4/ds4_engram_io.hpp:174
   (the DS4 engram - already chunked at 256 MiB, and it names RLIMIT_MEMLOCK but does not raise or name the exact
   limit) and src/metal/expert_pool.cpp:38 (the Metal/macOS `host_pin`). Both are outside item 2's stated scope (the
   report names the two `lock_resident` functions + `--ple-io ram`) and upstream 203be122 does not touch them.
   Whether to route them through the hardened helper (the DS4 engram would gain the raise + the named limit) is a
   follow-up.
3. **PR 1269 (page-lock parked conversations)** is a follow-up feature (open PR, feature-sized). Whether our parked
   -conversation tier holds unpinned K/V - the problem PR 1269 solves - is a separate audit; not this clean port's
   scope.
4. **The QFN `platform_memory_test` has no low-limit skip** (maya's does; upstream basalt reduces the lock size via
   `lock_test_bytes`). On an 8 MiB-hard box it reports FAILED environmentally. Adding a skip / reduction is a
   test-robustness change beyond the port; left as-is.
5. **CHANGELOG**: none added. Per the house pattern (89f6d6ffc) the integrator adds "one plain-words line per
   user-visible item among the merged branches that did not carry their own", under the existing unreleased section,
   and explicitly notes "the branch's own plan labelled win2-ik2's item 1.3.6 and asked for no entry, but this
   integration's plan asks for a 1.3.5 line per item and the Ling precedent (1.3.6-labelled code, a 1.3.5 line) is
   the house's". This change is user-visible (the lock behaviour and the message under a low limit), so the
   integrator may want a line; the individual port task does not carry one (the bs1p4 and gate-expf ports did not).

## Boundary disclosures

- The plan's /data/llm/ref clone is off-limits and no basalt clone existed in this worktree, so the upstream source
  was regenerated in-worktree: a blobless `git clone` of jesdga95/basalt at scratch/basalt (the one network
  operation - the ple-reader / glm-kv-int8 / sizing / draft-costing tasks did the same), the two commit diffs at
  scratch/8935b540.diff and scratch/203be122.diff, and the two PR bodies via `gh pr view 1788 / 1269 -R
  jesdga95/basalt`. The intake report was recovered from this repo's git history (4335a9de9) into
  scratch/REPORT-up-basalt-1207.md (the plan says to copy it into the worktree; it stays untracked under scratch/).
- No path outside the worktree was read, listed or written. The network fetches (git clone, gh) are network
  operations, not filesystem paths outside the worktree; /data/llm/ref was never touched.
- Everything written is under scratch/ (gitignored, untracked): the basalt clone, the two diffs, the report copy,
  the probe (scratch/port-basalt-memhold/probe.cpp), the build (scratch/port-basalt-memhold/build/), the HEAD
  comparison binary (scratch/port-basalt-memhold/head/), the card script (scratch/port-basalt-memhold/run.sh) and
  its embedded.py compile check.
- The card script is left **untracked** (scratch/ is gitignored and HEAD tracks zero scratch files - the house
  model; the manager accesses it in the working tree). The sibling port-ple-reader-lock task (abc5ab54c) force-added
  its card script as "the house way for scratch card scripts"; that branch is not merged into HEAD, and the recent
  port-basalt-sizing task (d38c6bec3) left its card script untracked, so this task follows the merged state. If the
  manager prefers it tracked, `git add -f scratch/port-basalt-memhold/run.sh` is the one-liner.
- The REPORT is committed with `-f` past the shared REPORT-*.md exclude (info/exclude), the house way; the PLAN
  (PLAN-port-basalt-memhold.md) is left uncommitted past its own exclude.
- Named-path commits throughout (git add of the specific files, never `git add -A`); no attribution lines (no
  Co-Authored-By / Claude-Session / Assisted-by trailers).
- No GPU run, no engine run, no nvidia-smi; serve/qfn_engine.py and serve/, engines/qfn/serve/ untouched (verified
  by `git diff --stat` over the range - empty), so nothing is owed to tools/saguaro/extract_qfn_engine.py.