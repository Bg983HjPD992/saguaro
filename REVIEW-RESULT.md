# REVIEW-RESULT - gfx12-ckpt-capture (the 1.3.7 BLOCKER: RX 9070 XT engine exit on a checkpoint restore beside a decoding slot)

**Verdict: MERGE-WITH-NITS.**

Reviewed `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` (4 commits: a96104b697 the step-1 cause record,
abcd5d0baf the fix + test + CHANGELOG, cc3923c1bc the docs, 8136d0c48a the REPORT; 7 files, +463/-31, of which the
code is one defaults table and its test) read-only against PLAN-gfx12-ckpt-capture.md and
REPORT-gfx12-ckpt-capture.md. **No correctness bug.** The change is the plan's step-3 fallback taken exactly as the
plan allows: the four batch-stack rows (SAGUARO_CKPT_POOL, SAGUARO_SLOT_CKPT_MOVE, SAGUARO_SLOT_COPY_DIRECT,
SAGUARO_SLOT_COPY_BATCHSYNC) leave the gfx12 defaults table, the switches stay in the tree opt-in and read exactly
as before, and the test pins the new table. The report's cause analysis is verified line by line against this tree
(section 2); the plan's named off-card checks re-ran green here, one at a time, CPU-only (section 4). One nit
(a wrong line citation inside the scratch step-1 note; the REPORT itself cites correctly) and three INFO
observations. No GPU was touched by this review; the manager's card list stands as REPORT section 8 wrote it.

## 1. The change, verified

- **engines/qfn/src/core/arch_defaults.cpp** - the gfx12 table (lines 25-46) drops exactly the four rows and keeps
  the six (GDN_HEAD, GDN_PP, GDN_CONVL2, GDN_NOY, CVEC_FUSE, Q8_PACKED). Nothing else in the file moved: the
  `SAGUARO_GFX12_DEFAULTS=0` early return (:23-24), the gfx1151 table (:49-76), the igpu functions (:79-124) and
  `apply_arch_defaults` (:134-168, user-set env wins at :137, `setenv(..., 0)` at :130) are untouched. The startup
  line's count is dynamic (`%zu` over `set.size()`, :143-147), so no hardcoded number goes stale - the only
  observable is the count and the named list, 10 -> 6, which is the fix's own observable and is disclosed. The new
  comment block (:34-44) carries the cause with file:line; every citation in it verified (section 2).
- **engines/qfn/src/core/arch_defaults_test.cpp** - the test really exercises the change: the gfx12 table is pinned
  at `t.size() == 6` for all three arch strings (:55, was 10), SAGUARO_Q8_PACKED stays pinned on (:61-65), and the
  four dropped rows are pinned OUT in a new loop (:66-71) - the fix is the drop, so pinning the absence is right.
  The apply check's unset list keeps all ten names (:189-192, so a leaked setting of a dropped row cannot change
  what the apply sets) and its size check is 6 (:193, was 10). The `SAGUARO_GFX12_DEFAULTS=0` empty-table check
  (:74-76) is unchanged.
- **CHANGELOG.md** - the fix bullet (:47-56) lands in the 1.3.7 section directly after the RX 9070 XT entry it
  amends (:38-46), names the four switches, states the cause in one sentence, states that the bytes are the same,
  and is honest that the four rows' share of the entry's lone 12 % / 30K reads 13 % was never measured apart.
- **docs/SETTINGS.md** - the arch-defaults paragraph (:2662-2669) now says the four are opt-in only on RDNA4 since
  1.3.7 with the reason and the crash pointer; the general switch table's `SAGUARO_SLOT_COPY_DIRECT` row (:2372,
  default off) needs no change and is consistent (the arch layer no longer overrides it on, so the effective gfx12
  default is the table's). **NOTICE.md** keeps the Strata PR 9169/9165 attribution (the code stays) and records the
  pullback. Both accurate.
- **scratch/gfx12-ckpt-capture/NOTES-cause.md** - the step-1 analysis record, force-added past the gitignored
  scratch/ (the house way). One wrong citation, NIT-1 below.

## 2. The report's cause analysis, re-verified against this tree

Every load-bearing file:line in REPORT section 1 (and the arch_defaults comment block) opens correctly here:

- The two crash strings: `conversation snapshot synchronize: ` at engines/qfn/src/core/conversation_state.cpp:46
  after `device_sync()` at :44; the restore chain `checkpoint_restore` (engines/qfn/src/program/generate.cpp:2538,
  prints "saguaro serve: checkpoint restore: " at :2553 - the only site of that string) ->
  `conversation_checkpoint_restore` (conversation_state.cpp:252) -> `sync()` (:264) -> `device_sync()` (:44).
- `device_sync()`'s two paths (engines/qfn/include/strata/core/capture_lock.hpp:50-60): the override path (:51) and
  the plain path (capture mutex + cudaDeviceSynchronize, :58-59) - the plain path cannot yield an event error, as
  the report says.
- The override: `ConvStreams::run` (generate.cpp:2490-2499) - `narrow_sync` then `cudaEventSynchronize` per scoped
  event (:2495-2497), no capture lock by design (the comment at :2485-2486;
  engines/qfn/src/core/conversation_copy.hpp:329-330 "A device sync is NOT taken and the capture lock is NOT held",
  `narrow_sync` at :334-346 - note the file is under src/core/, the report cites it by filename only).
- The events: `slot_writers()` (generate.cpp:20148-20157) -> `Verifier::commit_events` (engines/qfn/include/
  strata/core/verify.hpp:284-286) = `dcommit_ev_`; recorded at `cudaEventRecord(ev, cs_)` (engines/qfn/src/core/
  verify.cpp:5120) in `commit_deferred` (:5053) right after the commit graph launches on `cs_` (:5112).
- The captures on `cs_`: begin/end pairs verified at verify.cpp:3049/3056 (`capture` :3034), :3185 (`capture_commit`
  :3173), :4378/4390 (`capture_batch` :4371), :4433/4572 (`capture_commit_batch` :4417); the recapture triggers
  (:5101-5106, :4266-4269, `drop_host_graphs` :3478, the LRU bound verify.hpp:250-252) all open as cited.
- The racing threads: the admission read thread's first act (generate.cpp:21367-21377, run on the reader thread
  spawned at :21487-21490) and the setup thread (:22148-22161, `jp->setup = std::thread(...)` with
  `writers = slot_writers()`) - both under `ConvSyncScope` with the scoped events, both calling
  `checkpoint_restore`, both beside the serve thread. The race reconstruction (an admission-thread
  `cudaEventSynchronize` of a `dcommit_ev_` whose last record is on `cs_` while the serve thread holds `cs_` in
  capture mode) is structurally sound on this tree; whether HIP's rejection and the capture-poisoning work exactly
  as the log reads is the report's own open question 2, disclosed, and cannot be settled off-card.
- The wrap: `err = "verify layer " + std::to_string(l) + ": " + e.what()` at verify.cpp:2336, inside
  `record_window` (:1389) - so an open window capture at layer 6 when the engine died, matching the log's pair.
- The switch citations in section 2 / section 7: the four comments' figures all trace to generate.cpp - the ~118 MB
  zero-fill and "every byte is overwritten by the copy" (:374-377), the ~112 MB copy and "the same bytes are
  restored from another container, so the tokens are the same" (:410-415), the ~116 per-copy syncs and "the same
  copies in the same order on one stream" (:423-433), the GPU-to-GPU copy "~40-90 ms per admission on a 4-card
  split" (docs/SETTINGS.md:2372). The claim that none of the four gates the racing path holds: the scope/event wait
  and the captures are not behind any of the four getenv sites (:380, :418, :429, :16551).
- The machinery's age: 699ad582e5 (2026-12-11, added the four rows), b2a2c3360c (2026-12-11, the narrowed waits;
  its message's "twice in about 120 checkpoint mounts beside a decoding chat, RX 9070 XT" and the 132-mount
  validation quoted verbatim), 6c856de6c7 (2026-11-27) - all exist with the stated dates and content.
- The DFlash2 window cap is a separate mechanism the change does not touch (generate.cpp:7236-7250, gated only by
  SAGUARO_GFX12_DEFAULTS, not by the four) - section 7's "stays on" holds.

The base disclosure checks out: the plan names saguaro/q1-rel-137 (v1.3.7-rc5); this branch is off cde67168cb (the
1.3.7-rc1 tree + slot-picture-saves). rc5's commits (8bae015fe3, b890095596, 57a817ceee, f085d95508) are NOT
ancestors here (merge-base verified) and touch only CHANGELOG/VERSION and the dp4a files (dp4a_mmq.hpp/.cu,
dp4a_tab_test.cpp, moe_mmq.cu, CMakeLists.txt) - nothing in the racing path or in arch_defaults, so the report's
"the analysis and the change hold on both" stands. The crash log plans/q1/gfx12-ckpt-capture/crash-mortar-0017.log
is absent from the worktree and from the whole history (no plans/ directory, no git-log hit) - the report's
disclosure is exact, and its open question 1 (the manager confirms the log matches the reconstruction) is owed.

## 3. The brief's checklist

- **Correctness bugs**: none. The diff removes four table rows and rewrites comments/docs; no logic changed. The
  switches' code paths are untouched, so a user setting any of them by hand gets exactly the pre-change behaviour
  (apply keeps a user-set env, :137).
- **Feature-OFF byte-identity**: with the four switches unset or 0 on any host, the code paths are the ones that
  have run for years ("off by default" at generate.cpp:374/:410/:423/:16549); the change only stops the gfx12
  defaults layer from turning them on. Non-gfx12 arches and the SAGUARO_GFX12_DEFAULTS=0 path are untouched. The
  only behaviour change anywhere is the intended one: gfx12 hosts without the env set no longer get the four on.
- **Locks / threads / stdout**: no new lock, no nested acquire, no new thread, no new output line. The one stderr
  change is the startup line's count and list (10 -> 6) - the fix's observable, disclosed; the line is a single
  fprintf (:143-148), no interleaving question.
- **Generated file**: serve/qfn_engine.py and engines/qfn/serve/server.py are not in the diff (verified by name
  over the range) - the rule is moot and honoured.
- **Tests that really exercise the change**: yes - arch_defaults_test pins the table's size, Q8_PACKED's presence,
  the four rows' absence, and the apply's set size; re-run green here (section 4). tools/test_repeatable_switches.py
  classifies switch NAMES only (the four stay classified; no defaults parsed - verified), so its non-run is right.
- **No paths outside the repo, no secrets**: the diff's only outside-repo string is the disclosed absent crash log
  path; the secret scan over added lines is clean (the single hit is the report's own "No secrets" sentence).
- **Hygiene**: each commit touches exactly its named files (verified per commit); no attribution trailers; the tree
  is clean; the REPORT and NOTES were force-added past the shared info/exclude (REPORT-*.md at its line 28,
  scratch/ at :40) the house way.

## 4. Tests run here (the plan's named modules, one at a time, CPU-only, no GPU)

- **arch_defaults_test** (the plan's "arch_defaults tests"): rebuilt from the committed source with
  `g++ -std=c++20 -Wall -Wextra -I engines/qfn/include` over arch_defaults_test.cpp + arch_defaults.cpp - zero
  warnings - binary under scratch/gfx12-ckpt-capture-review/; run: "arch_defaults_test: OK", rc 0. The gfx12
  startup line reproduces REPORT section 6's string exactly: "saguaro: gfx12 (RDNA4): 6 exact speed switches on by
  default ...: _GDN_HEAD _GDN_PP _GDN_CONVL2 _GDN_NOY _CVEC_FUSE _Q8_PACKED". The CMake target exists as cited
  (engines/qfn/CMakeLists.txt:1854-1856).
- **tools/check_non_linux.py**: rc 0 - "30 of 31 source(s) checked, 1 skipped" (the mtp.cpp ggml.h skip,
  pre-existing) - the report's result reproduces exactly.
- **The plan's hipcc/nvcc -fsyntax-only clause**: cannot run here - `which hipcc nvcc` is empty (verified); no
  device code changed (arch_defaults.cpp is pure host C++ and compiled clean with -Wall -Wextra above; the rest is
  docs, a test and notes), so the repo's HIP syntax check has no changed HIP source to check. The engine build
  (CUDA sm_75 + HIP gfx1201) is the manager's - card-list item 1.

## 5. Findings

**NIT-1** - scratch/gfx12-ckpt-capture/NOTES-cause.md:19 cites the throw of "native MMVQ launch: " at
engines/qfn/src/kernels/cuda/native_mmvq.cu:1097; the throw is at native_mmvq.cu:1850 (:1097 is a DP4A instruction
inside a `__device__` apply). REPORT section 1 cites :1850 correctly - the error is confined to the scratch step-1
note, no code or report impact; a one-character-class fix closes it whenever convenient.

**INFO-1** - the amending bullet is necessary because the older 1.3.7 entry (CHANGELOG.md:38-46) still says the
checkpoint-pool / slot-copy batch stack "join the architecture's default switches". The new bullet (:47-56) opens
by naming "the entry above", so the section reads correctly as an accumulating prerelease log - no action owed -
but the manager should keep the pair together wherever the 1.3.7-final notes land (the report's open question 5).

**INFO-2** - the plan's step-2 bar ("fix properly if small") was declined on certainty grounds (the watch-stream
fix moves the batch commit's completion signalling on every host and cannot be verified without a card), with the
design parked in REPORT section 5 for 1.3.8. The plan's own fallback clause covers this, the report states the
honest limit (the drop lowers the odds, it does not close the structural hole - the lock-free event wait runs on
every admission whatever the defaults), and the repo's culture holds hot-path changes to card verification. The
judgement is sound and disclosed; the manager owns whether 1.3.7 must be crash-proof on gfx12 before 1.3.8.

**INFO-3** - the report's speed answer (section 7) is honest but partial by nature: the four rows' share of the
entry's lone +12 % / 30K reads +13 % was never measured apart (699ad582e5 owed the 9070 XT A/B), so what is given
back is stated as "admission latency returns to the pre-1.3.7 cost" plus the per-admission figures - exact only up
to that unmeasured share. The owed A/B is card-list item 4.

## 6. The manager's card list (no GPU run here; stands as REPORT section 8 wrote it)

1. Engine build on the card box: CUDA sm_75 + HIP gfx1201 (the change is host C++ only - a formality, but the build
   compiles the new comment block and the test).
2. The 9070 XT start line: "6 exact speed switches on by default" naming _Q8_PACKED and not the four batch rows.
3. The mortar repro arms, long runs (a clean short run proves nothing either way - the report says so): (a) the
   defaults as shipped here, (b) the four rows set by hand (the 1.3.7-rc3 shape where mortar crashed), (c)
   optionally a CUDA host with the four set by hand (the plan's step-4 question on real traffic); the state check
   (SAGUARO_KV_VERIFY) over a long run as b2a2c3360c's 132-mount validation did.
4. The owed 9070 XT stack A/B (699ad582e5's, now also pricing this pullback): solo + 2 chats, greedy tokens equal,
   the four rows on/off.
5. If 1.3.8 takes the watch-stream fix: the batch-commit path's exactness gate (greedy tokens equal is trivially
   expected; the completion ordering is new - the long-run state check and the 132-mount shape).

## 7. Record

REVIEW-RESULT.md is the only file written and committed by this review (it overwrites the previous review's tracked
REVIEW-RESULT.md, the house pattern; the shared info/exclude names it at line 42 but the file is tracked, so the
add needs no force - git add -f used per the house way regardless); nothing else edited or committed. The plan's
named test modules re-ran green here one at a time, CPU-only; no GPU, no engine, no CUDA/HIP binary, no nvidia-smi
was touched; nothing outside the worktree was read, listed or written; no sub-agents; no questions asked; relative
paths only, no cd, no git stash, no git add -A; the review's build and outputs are under scratch/gfx12-ckpt-capture-review/.