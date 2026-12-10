# REPORT-up-basalt-1209

Plan: ./PLAN-up-basalt-1209.md - Ken's 12-09 upstream intake survey of jesdga95/basalt ("check our regular upstream
sources for things which might be relevant to bring in", and its open PRs). REPORT ONLY: no code changed, nothing
built, no GPU touched, no path outside this worktree read or written. This report is the whole deliverable; it is
committed alone (force-added past the shared REPORT-*.md exclude, the house way), named-path, no attribution lines.

## What this is

A survey of basalt's commits since the 12-07 intake's snapshot and of every PR opened since 2026-12-07, grouped by
area, each item classified ALREADY-HAVE (with our file:line) / NOT-APPLICABLE (why) / PORT (what it gives us,
engine/backend, exact or numerics-changing, rough agent-hours, risk) / IDEA, a top-10 ranked PORT list, and the
license position per source. The 1.3.5/1.3.6 bug classes the plan names (low-RAM OOM at start, building for the
wrong GPU arch, small-card VRAM reserve, Windows build/setup) are flagged first, per the plan. Basalt is still the
closest upstream: MIT, one author's core plus a contributor stream, and - like us - a Strata descendant whose
qwen4exp engine grew expert caches, elastic/streamed KV, conversation caches, PLE/n-gram SSD reads, DFlash 2 and MTP
drafters, continuous batching and a C++ serve layer in the same months ours did.

## Sources, method, and disclosures

- The plan's input files were never copied in: plans/q1/upstream-1209/ does not exist in this worktree, in any ref,
  or in /data/llm/maya (checked `git log --all -- plans/` and `git ls-tree` over every ref). The plan's other
  source, the local clone at /data/llm/ref/basalt, is outside this worktree and off-limits under the run brief -
  the same conflict the 12-07 run hit and resolved the same way (its report's Sources section): both inputs were
  regenerated inside the worktree. A full clone of github.com/jesdga95/basalt at scratch/basalt (5991 commits, main
  at 651187983, 2026-12-09 18:03 -0700) and the open-PR list via `gh pr list -R jesdga95/basalt --state open`
  (132 PRs; the ksanislo account's token worked). The regenerated files are scratch/jesdga95_basalt.commits.txt
  (439 commits, one line each: hash, date, author, subject) and scratch/jesdga95_basalt.prs.txt (67 open PRs opened
  since 2026-12-07: number, date, author, branch, title; the full 132-PR list is scratch/jesdga95_basalt.prs.all.txt).
  Both stay in scratch/ (ignored); the plan says commit only this report.
- The commit set is the ancestry delta 07bf510c..651187983 - the 12-07 intake's snapshot to current main - which is
  the correct "new since 12-07" set: `git log --since=2026-12-07` returns only 370 of them because this machine's
  timezone is PST and the 12-07 snapshot is 18:29 UTC. By commit date the 439 are 124 on 12-07, 191 on 12-08,
  124 on 12-09. The bucketing that produced the table below is scratch/bucket.py -> scratch/buckets.json; every
  one of the 439 hashes appears in exactly one table row (row totals sum to 439).
- PR bodies were read with `gh pr view N -R jesdga95/basalt` for the 10 leading candidates (1857, 1888, 1999, 2026,
  2063, 2077, 2088, 2090, 2094, 2123; the texts are in scratch/prs/). The other 47 new PRs are judged from title +
  branch, as the plan allows, and are marked "(title+branch)" in the table.
- The previous intake is scratch/REPORT-up-basalt-1207.md (restored from `git show
  saguaro/q1-up-basalt-1207:REPORT-up-basalt-1207.md`; read in full). Its top-10 and its seven port branches -
  saguaro/q1-port-basalt-{draft-costing,drafter-graphs,gate-expf,glm-kv-int8,memhold,robustness,sizing} - are
  reviewed and queued (verified: all seven branches exist, none is merged into HEAD), and nothing below re-proposes
  them. Ten of the 67 open PRs (1713, 1739, 1740, 1753, 1766, 1778, 1781, 1782, 1820, 1829) were classified there
  and are cross-referenced, not re-classified.
- Base disclosure: this worktree's HEAD is 39e2655b4f ("dev: 1.3.6-dev - VERSION and the CHANGELOG's unreleased
  section") on branch saguaro/q1-up-basalt-1209, cut from saguaro/dev. The 1.3.5/1.3.6 items cited below as "ours"
  (image_arch.hpp, vram_late.hpp's reserve machinery, the Windows build/setup work) are in HEAD. The seven
  basalt port branches and burst-a/burst-b are NOT merged; citations name files as HEAD carries them, and a port
  task picking any of them up must branch from the right base (open question 1).
- No GPU was used and none is needed: every ALREADY-HAVE/PORT judgment below is a read of sources in this tree, of
  the basalt clone, or of PR text. No builds, no test modules (the plan names none).
- Boundary discipline: everything written is under this worktree (the report, scratch/). `gh` and `git clone` are
  network reads, not filesystem paths outside the worktree. Nothing under /data/llm/ref, /data/llm/maya, /tmp or
  /opt was read, listed or written (one `wc -l` of a scratch file via /tmp/opencode for bucket arithmetic; nothing
  else). The plan's /data/llm/ref/basalt was never touched; the fresh clone replaced it.
- Table format: the plan asks for a full classified table. With 439 commits the house one-line-per-item form would
  run past 1000 lines; this report gives every commit a row (area, count, the full hash list, a row verdict) plus
  per-item notes for every item with an action (PORT/IDEA/AUDIT/ALREADY-HAVE cross-reference). Pure NOT-APPLICABLE
  items are classified by their row's group verdict with the reason stated. Every hash is classified exactly once.

## The 1.3.5/1.3.6 bug classes, flagged first (per the plan)

Basalt's own 1.3.5/1.3.6 CHANGELOG names four bug classes we hit; upstream fixed all four in this window. Status
of each against our tree:

1. **Low-RAM OOM at start.** Basalt b583adde4 puts the n-gram table inside the start's one total budget (and 1.3.5's
   `--ple-io auto` picks the PLE read mode from what is free). Ours: the start's total accounting was not re-audited
   since 12-07; the n-gram/PLE table's place in the one total is an open audit item (row B-ple, top-10 #6). The
   robustness port branch (queued) covers the related PR 1727 landing (05d1b7474, row B-ple).
2. **Building for the wrong GPU arch.** Ours is fixed in HEAD: image_arch.hpp (+ its test) landed with the qsa-tc
   fixes (30d4ac3c46 is the last touch). Upstream reached the same lesson independently in this window and went
   further: b5145c26c replaces a bare `major == 12` device check in hc_fused.cu with `cuda_cc_is_ours(major, minor)`
   ("the fused hyper-connection read asks whether the card is the build's own, as every other check does"), and
   48ccd3a5c gates its new wide-MMVQ kernel through `cudaFuncGetAttributes`' ptxVersion rather than the device's
   compute capability. Ours: one device-attribute-gated selection remains unaudited - qsa_select.cu:2296's
   `prop.major == 7 && prop.minor == 5` picks the Turing warp kernel from the card's attributes, not from what the
   image actually carries. Audit item, top-10 #3.
3. **Small-card VRAM reserve.** Basalt landed a per-model VRAM reserve system in this window: 645385e43 adds
   include/basalt/models/vram_reserve.hpp (per-model default reserves, a 300 MiB shrink on <=12 GB cards, a
   vram_reserve_test), 1.3.6 raises the small-card reserve to 1536 MiB with engine auto-shrink, and PR 2077 (open,
   body read) moves Qwen4-35B-A3B's default reserve to 544 MiB with measured gains: +92 slots on a 16 GB card and
   decode 435.9 -> 450.8 tok/s. Ours is ALREADY-HAVE in mechanism and better in one respect: src/core/vram_late.hpp
   (#1026) measures what a start and its first requests actually take after the plan, per GPU/pack/settings
   (vram-late.txt), keeps it free beside the reserve from the next start on, lowers the reserve on a small card
   (vram_late.hpp:199) and feeds a short-start figure back (Tracker::short_mib, :156); pin_budget.hpp:9-18 splits
   soft/hard reserves and never fails a start over them (:14). What upstream has that we lack is prior knowledge:
   their per-model defaults are measured numbers that work on a cold start, before any vram-late.txt exists. IDEA
   (top-10 #7): seed our defaults from upstream's measured figures (544 MiB for Qwen4-35B-A3B is the one published
   here). Their auto-shrink matches ours; no port needed.
4. **Windows build/setup.** Basalt's Windows work continued in this window: engine probe finds the CUDA folder,
   NTSTATUS decode, and three serve-side deadlock fixes - 720f7f35c (a `BufferedReader.close()` on a zombie pipe
   deadlocks when the reader's pump thread is still blocked), c9b7991e5 and bfc632c4e (the same class), plus PR
   2088 (WSL2 pinned-memory fallback) and docs PRs 2122/2125. Ours: serve/server.py carries the same shape - a
   pump thread (server.py:1901, :1978) reading engine pipes while `proc.kill()` runs at :1971/:2158/:2172 - and
   our Windows support is new (1.3.5), so the class is live. The WSL2 half is ALREADY-HAVE in part:
   engines/qfn/src/core/layer.cpp:628-634 already falls back when `cudaHostRegister` fails under a pinned budget
   (SAGUARO_KV_HOST_REGISTER); the `token_embd` half of PR 2088's fix was not checked (audit note). Audit + borrow,
   top-10 #2.

## Top 10 PORT candidates (ranked by expected value for us)

None of these repeats 1207's top-10; all seven of its port branches are queued and untouched below. Hours are
rough agent-hours, risk is against our pinned-exactness goals (T4 sm_75, P40 sm_61, RX 9070 XT gfx1201, Mac Metal
M2; no sm_80+ cards).

1. **int8 KV finite-range hold (PR 1999, OnMoGa, body read).** "Keep every KV writer inside the finite half range
   so a huge value cannot poison attention": the writer holds values to the finite fp16 range and the read side
   guards with `isfinite`. Ours: engines/qfn/src/kernels/cuda/kv_q8.cu:54-60 writes amax/127 scales with a
   -127..127 clamp but NO finite-range hold and no read-side guard; src/kernels/cuda/glm_lat8.cuh has no inf/
   isfinite/65504 handling either (verified by grep this session). Both int8-KV paths are gated and off by default
   (QFN `--kv int8` behind gate G-C; GLM SAGUARO_GLM_KV_INT8), but both are shipped, documented switches, and the
   fix is EXACT and a no-op for in-range values. PORT: QFN + GLM, exact, ~2-4h, low risk. The fp16-pool-writer half
   of their fix applies to our default path the same way.
2. **Windows serve shutdown/pump-thread deadlock class (720f7f35c, c9b7991e5, bfc632c4e; docs PRs 2122/2125).**
   Their fixes: never close a pipe's BufferedReader while the pump thread can still block on it; kill-then-drain
   ordering; the same for engine exit. Ours: server.py:1901/:1978 pump + kill at :1971/:2158/:2172 is the same
   shape and our Windows path is new. AUDIT + BORROW: serve/, exact (no kernel math), ~4-8h, low risk. Also folds
   in the PR 2088 `token_embd` half-check (row M1).
3. **Device-attribute-gated selection audit (b5145c26c's class).** Upstream's rule: every kernel-selection check
   asks whether the card is the build's own (cuda_cc_is_ours) or what the image carries (ptxVersion via
   cudaFuncGetAttributes, 48ccd3a5c), never the device's raw compute capability. Ours: image_arch.hpp covers the
   1.3.5 sites, but qsa_select.cu:2296 (`prop.major == 7 && prop.minor == 5`) and any other attribute-gated launch
   selection need an enumeration and a ruling each. AUDIT: QFN kernels, exact, ~2-4h, low risk. This is the
   bug-class-2 follow-through and protects every future port that touches kernel selection.
4. **Batch-window slot independence (d63c9e5a3).** "A batch window wider than 8 rows takes the fused GDN so a
   slot's tokens don't depend on other slots' rows" - the unfused recurrence chain rounds rows differently, so
   window width leaked across slots. This is exactly our burst-b design's section-5 invariant (a slot's tokens must
   not depend on other slots' drafts) and the same class the gate-expf port branch addressed. At HEAD (kMaxT=8)
   the leak cannot fire in decode, but burst-b1's T=16 wide windows (unmerged) would hit it, and any future
   window-width change would. AUDIT + possible FIX: QFN verify/GDN path, exact, ~2-4h, medium risk (touches the
   recurrence's row handling - needs the burst-b parity gates).
5. **cgroup-aware free memory (PR 1670, landed as 8a16349bb + f61c39009).** 1207's F2 verified zero cgroup
   awareness in our tree; upstream landed a unified read (gpu_mem_info) that subtracts the cgroup limit in
   containers. Our deployments are increasingly containerized. PORT: src/platform/memory.cpp family, exact, ~4-8h,
   low risk. (1207 ranked this F2; it survives here as a top-10 because the upstream implementation now exists to
   borrow.)
6. **Start's one total includes the n-gram table (b583adde4 + 1.3.5's `--ple-io auto`).** The bug-class-1 fix:
   budget the n-gram/PLE table inside the start's single total so a low-RAM box fails the start with a message
   instead of OOMing mid-load. AUDIT + PORT: QFN start path, exact (accounting only), ~4-8h, low risk. Coordinate
   with the queued robustness port (PR 1727's landing, 05d1b7474, touches the same budget).
7. **Seed VRAM-reserve defaults from upstream's measured figures (645385e43 + PR 2077 vs our vram_late.hpp).**
   ALREADY-HAVE in mechanism (vram_late measures, keeps, lowers on small cards, feeds back short_mib); the gap is
   cold-start prior knowledge. IDEA: seed vram-late defaults with their published per-model numbers (Qwen4-35B-A3B:
   544 MiB, +92 slots and 435.9 -> 450.8 tok/s on 16 GB). ~1-2h, exact, low risk.
8. **Thinking guards (8636be73d landed, PR 1859 open).** Opt-in `--thinking-max-codeblocks` (end thinking when it
   keeps writing code blocks) and PR 1859's phrase-loop end (stop when thinking repeats a passage). Ours:
   serve/loop_guard.py covers exact token periodicity, escalation, tool-repeat and short-stops - but not
   code-block or phrase loops, which are a different failure shape (the model loops prose, not tokens). PORT:
   serve/, exact (output-shaping only), ~2-4h, low risk. Both are opt-in upstream; keep them so.
9. **Loan/settle lifecycle fixes (03e897d4d #1767, 4b9700c3a #1775, e5550a146, PR 2123).** #1767: a one-slot read
   returns its expert loan in the background instead of before the first decode window; #1775: settle cache_regrow
   after KV maps on paged drivers; e5550a146: low-VRAM settle + whole-complement swap places; PR 2123 (body read):
   settle the last window's commit before a checkpoint restore (8 lines in slots.cpp). Ours: the expert-loan
   return path and the checkpoint-restore settle were not audited since 12-07. AUDIT: QFN slots/loan path, exact,
   ~2-4h, medium risk (settle ordering touches the memory model - run the parity gates).
10. **Conversation-cache total cap + page-locked parked K/V (PR 2090 body read; 76e8077e3 and the Mayank
    park-lock series).** PR 2090: `--conversation-cache-total-mib` caps ALL parked RAM including idle slots'
    conversations (ours caps the slot budget via SAGUARO_ELASTIC_SLOTS_MIB but not total parked RAM - grep found
    no total cap in session_dir.cpp/conversation_file.cpp). 76e8077e3 page-locks parked K/V (the 1207 memhold port
    flagged PR 1269's page-locking as the larger open feature; Mayank's series is that feature landing upstream).
    FEATURE/IDEA: serve/ + core/, exact (policy + pinning), ~8-16h, medium risk. Upstream measured the class; the
    memhold port branch (queued) is the natural home.

Not in the top-10 but worth the manager's eye: PR 2103 (body read) fixes a `slot_drafts` data race in their serve -
audit ours for the same cross-thread state (pump thread vs request threads); PR 2111 (AVX-VNNI-INT8 NVFP4 gate/up
fuse) would change our ik2 CPU numerics (src/ik2/ik2_cpu.cpp:142-232 does fp32 FMA on unpacked nibbles) - IDEA,
measure first; PR 2026 (body read) fails a model's checks at start when the Python lacks the tokenizer's packages -
audit our server.py's start-time check; PR 2094 (body read) is largely ALREADY-HAVE (src/hy4/hy4_lane.cpp:73-80,
:219, :592 already reads `sched_getaffinity(0)` - the calling-thread mask - so HY4 L3 workers stay inside the
affinity set; audit only); PR 2063 (body read) is a driver-call-from-wrong-thread deadlock class whose one site we
already avoid (engines/qfn/src/prefill/prefill.cpp:1539's warm_gemm_libraries runs synchronously on the calling
thread, :1824) but whose class applies to our `std::async` sites (prefill.cpp:3780/:3828 PLE gathers, :6281
next_run_) - audit.

## What the previous intake already covered (not repeated below)

- 1207's top-10 and its seven port branches (draft-costing, drafter-graphs, gate-expf, glm-kv-int8, memhold,
  robustness, sizing): reviewed, queued, unmerged. Their items are not re-proposed; where a 1207 item's upstream
  counterpart landed in this window, the table row says so.
- **PRs classified in 1207 that merged into main within this delta** (verified by intersecting the 1207 report's
  numbered PR set with the `(#NNNN)` subjects of the 439 commits - an approximation disclosed under Open
  questions): 1043, 1044, 1148, 1461, 1477, 1489, 1660, 1700, 1721, 1722, 1723, 1725, 1750, 1751, 1767, 1770,
  1775, 1824, 1827, 1828. 20 of the 146 PRs 1207 saw are now merged; 81 distinct PR numbers landed as commits in
  the delta, the other 61 having been opened or numbered outside 1207's extraction. The table marks the merged
  ones "1207-classified, landed".
- The bs1-era ports (q5_0 offset, ple-reader, suffix drafter, qwen4 tok tags, segment tokenize, vision min_tokens)
  are in HEAD or on their merged branches per 1207's report; nothing below touches them.

## The classified table - 439 commits, 07bf510c..651187983

Row totals sum to 439; every hash appears once. Verdict codes: AH = ALREADY-HAVE (file:line given), NA =
NOT-APPLICABLE (reason), P = PORT (top-10 # given), I = IDEA, A = AUDIT (cross-ref top-10 or named below).

### A-qwen4-kernels (42) - qwen4exp engine kernel stream

Hashes: 0a8c0f18f 0b9eb78a4 14e0a6c21 19859a007 1ceae23cc 27a9127bf 2a1335883 2d3240840 33c18815a 394f70c9b
416337056 41794fff1 589c40658 651187983 679986a4a 67bf76a6f 6ecaf8bf7 70ae16d5b 759b55cda 8180429ad 92ecefa95
9492feedc 9bb9dbba2 9f29928b8 a1887298b a3df53336 b0c44b4cb b3477363d b8953f40a b8ce777fa ba6bb2fe7 bbe4b4e71
c07646fe4 ca12ae663 cf1bf951f d085453f2 d0b14d189 d63c9e5a3 e619bcc82 f08b91137 f0ddeb060 faaf72df1

Row verdict: basalt's own qwen4exp kernel work on THEIR pack format (native Q8_0 dense, their MTP/DFlash drafts,
their hc8/GDN variants). Most items are NA (their packs, their kernel families, sm_80+-leaning schedules); the
actionable ones:

- d63c9e5a3 - P #4 (batch-window slot independence; exactness invariant).
- 0a8c0f18f (Leviathan-style exact rejection wired into DFlash 2 solo+batch): I - our rejection machinery exists
  (engines/qfn/include/strata/core/spec_prob.hpp, full Leviathan sampler, SAGUARO_SPEC_PROB=1 default off) but
  builds q-lists only for MTP drafts; DFlash 2 drafts are point masses. Wiring DFlash 2 through it is a feature
  extension, not a gap-fix. We have no DFlash 2.
- 33c18815a (#1489), e619bcc82 (#1518), 6ecaf8bf7 (#1832), 27a9127bf (#1681): 1207-classified, landed - sizing/
  robustness follow-ups absorbed by the queued sizing/robustness ports; no new action.
- 92ecefa95, d0b14d189, c07646fe4, 41794fff1, 2a1335883, a3df53336, 8180429ad, 679986a4a, 67bf76a6f, 70ae16d5b,
  759b55cda, 9492feedc, 9bb9dbba2, 9f29928b8, a1887298b, b0c44b4cb, b3477363d, b8953f40a, b8ce777fa, ba6bb2fe7,
  bbe4b4e71, ca12ae663, cf1bf951f, d085453f2, f08b91137, f0ddeb060, faaf72df1, 0a8c0f18f-except-as-noted,
  0b9eb78a4, 14e0a6c21, 19859a007, 1ceae23cc, 2d3240840, 394f70c9b, 416337056, 589c40658, 651187983: NA - their
  pack/kernel internals (Q8_0 dense layouts, MTP draft graphs, hc8 variants, GDN schedules, launch configs tuned
  on sm_100/120 cards); no twin in our tree and no arch class we run. 651187983 is main's tip (a kernel tweak);
  0b9eb78a4's test-pattern note is kept in row O-tests.

### A1-blackwell-kernels (25) - sm_100/120 kernel work

Hashes: 103db88c2 230c9405f 25a08270b 36a9fda6d 3915e4ddb 4a0b1317d 4fe122069 624a31491 663864712 7caf2a0ed
8dc7c0471 8f6f00c6f 9d56d23bc 9dab096b6 ade36f677 b076c5d46 b31e9398d b5145c26c c75c73c0a cf3fcd85e d8ea30b8a
e3104a816 e33b9c73e e55557b8b ec0ceb456

Row verdict: NA for our hardware - Blackwell/new-arch kernels (TMA schedules, sm_100/120 MMA, 5090-class tuning);
we have no sm_80+ card (T4 sm_75, P40 sm_61, gfx1201, Metal M2). Cross-references:

- b5145c26c - A #3 (the cuda_cc_is_ours rule; the bug-class-2 follow-through). The kernel itself is NA; the RULE
  is what we borrow.
- 7caf2a0ed - A (a launch-dimension bug: "a prompt chunk of 65536 rows launches" off the grid's x - the control
  vector kernel takes tokens on the grid's x axis). Their kernel is NA, but the bug class (grid-x dimension limits
  on wide chunks) is worth one grep of our launch configs during the #3 audit.
- 8f6f00c6f (#1722), e33b9c73e (#1721), e55557b8b (#1723): 1207-classified, landed; absorbed by queued ports.
- 624a31491, 8dc7c0471, 9d56d23bc, b31e9398d, cf9a5eafb, e3d25c4c0, 513f73986, ee6cde1f5: NA here; the STQ-related
  ones are classified in row STQ (license), the rest Blackwell-internal.
- Remaining (103db88c2 230c9405f 25a08270b 36a9fda6d 3915e4ddb 4a0b1317d 4fe122069 663864712 9dab096b6 ade36f677
  b076c5d46 c75c73c0a cf3fcd85e d8ea30b8a e3104a816 ec0ceb456): NA - Blackwell-only kernels/schedules.

### A2-wide-mmvq (1)

Hashes: 48ccd3a5c

NA for our cards - the wide exact masked-MMA MMVQ (ncols > 8, `native_mmvq_wide_*`) is gated `__CUDA_ARCH__ >=
800` AND host-side `major >= 8 && ptxVersion >= 80` via cudaFuncGetAttributes (the bug-class-2 gate pattern -
convergent with our image_arch lesson; cite in the #3 audit). Their pp32768 numbers are 5090-class. Relevant to us
only via burst-b1's T=16 wide verify windows (unmerged branch): at HEAD kMaxT=8 and our native_mmvq.cu's
MAX_NCOLS=8 (multi path refuses > 8), the class cannot fire; if we ever get an sm_80+ card, this is the first port.
I for the future, NA now.

### A-mxfp8-q8tc (25) - MXFP8 + Q8 int8-TC prefill cluster

Hashes: 11367e3b7 126a9717a 16b6ffc16 27e02db1b 29167b8e5 29c0cf68e 2b837c9f3 2ba7a3e6b 394f9e807 414427f39
47300561f 81c623d40 82c24c5d2 9234b4565 9789224e0 a48a77554 a8c169d3e a9b714a4d accd7f94c b1c7f7b70 b6b270cac
c1f62527b c631b987c c696074aa d8b1b7044

Row verdict: NA hardware - this settles 1207's open question on the cluster. The Q8 int8-TC dense prefill path
(27e02db1b: Q8_0 dense on int8 tensor cores, pp32768 15.6K -> 17.9K on a 5090, KLD +0.0002, bit-for-bit against
their own FP16 route via q8_gemm_test) is TMA-gated: scratch/basalt/src/prefill/q8_gemm.cu:552 calls
`cuTensorMapEncodeTiled` (CUDA 12.0 driver entry, sm_90+ hardware), so the path cannot run on sm_75/sm_61. The
MXFP8 half is sm_89+/sm_120-only. I (concept): a W8A8 int8-TC prefill variant for our native Q8_0 dense packs
would be a from-scratch kernel on our prefill family with changed numerics - only worth it with a measured
prefill-bound workload on an sm_90+ card, which we do not have. 394f9e807 (#1043): 1207-classified, landed.
Remaining: NA (their pack layouts, 5090 tuning).

### A3... (merged into A-qwen4-kernels above)

### A9-robustness (19) - robustness/arbitration follow-ups

Hashes: 03e897d4d 1d13c4914 28f643362 2d1e09193 52509a6f3 64ac202b3 6824c36ef 69d764065 6a097abe3 6c8e5f037
76078c1cd 8bee0f7bc a6cb577fc a70d6c19d a9a9b0d8c b91642c11 e14d0ea78 e522e11b3 ed6e364b2

Row verdict: mostly 1207-classified robustness/sizing items now landed - absorbed by the queued robustness/sizing
ports, no new action: 03e897d4d (#1767, also top-10 #9), 69d764065 + 6824c36ef (#1736), e522e11b3 (#1461),
64ac202b3 (#1780), a6cb577fc (#1356), 28f643362, 1d13c4914. The rest:

- ed6e364b2 (#1698): A/NA-shape - "replan placement on a KV-pool shortfall instead of rejecting startup". Our
  ik2 is elastic-first (src/ik2/ik2_main.cu's kv_grow takes from the expert tier at request time, then fails the
  REQUEST with a message - the 1.3.3 CHANGELOG's IK3 behavior), not a startup-reject planner, so the fix's shape
  does not map; the CONCEPT (replan rather than reject on shortfall) is already our design. The ik3 branch's
  placement work is the live version. No action beyond noting convergence.
- 76078c1cd (#1795): NA - grammar-only `additionalProperties` fix; we run no constrained decoding (row E).
- 2d1e09193, 52509a6f3, 6a097abe3, 6c8e5f037, 8bee0f7bc, a70d6c19d, a9a9b0d8c, b91642c11, e14d0ea78: A -
  arbitration/robustness internals on their slots/loan/batch machinery; the queued robustness port carries the
  audit; no separate action.

### B-ple (7) - PLE / n-gram

Hashes: 05d1b7474 27f1d1117 2d54d31f7 45ed62e9f b583adde4 baaf3f482 bf5f408e3

- b583adde4 - P #6 (n-gram table inside the start's one total; bug-class-1 fix).
- 05d1b7474 (#1727): 1207-classified (item 7), landed - the queued robustness port's audit covers it.
- 2d54d31f7 (#1833), 45ed62e9f (#1827), baaf3f482 (#1785 dup), bf5f408e3 (#1776): 1207-classified, landed.
- 27f1d1117: A - PLE read-path tweak; the ple-reader port (bs1p4) and robustness port cover the family; re-check
  during #6's audit.

### C-drafting (20)

Hashes: 01ded3413 0a8fc0cae 12932954f 2a9988085 2db672969 3b5a42fa8 45d6c0dca 61e04b23b 61e9eb3bb 7a5c47f1b
7d37c90b4 a23647f41 a8ef897ac b23dff00c b73070182 cc674b300 d1666d593 de963f178 f75e3eb80 f7e8e3040

Row verdict:

- 01ded3413 + d1666d593 (#1515): 1207-classified (item 9, top-10), landed - the drafter-graphs port's audit
  answered "bug class does not exist in our tree"; d1666d593 is its test. No action.
- 12932954f (#1700, DMTP drafting): 1207-classified (C5, IDEA), landed - upstream proof the idea works; still an
  IDEA for us (we have no DMTP drafter).
- 7d37c90b4 (#1735): 1207-classified, landed.
- 61e9eb3bb + 61e04b23b (commit-warm failure leaves the early commit off; diag keeps its own warms): A - warm
  failure handling; our draft warm path was not audited for the same "failure leaves a flag off" shape. Fold into
  the #9 audit.
- f75e3eb80 (a batch slot's short read writes its draft K/V into the slot's own store): A - slot-isolation class,
  same family as #4; fold into the #4 audit.
- 0a8fc0cae: I (see row A, top of this section).
- 2a9988085, 2db672969, 3b5a42fa8, 45d6c0dca, 7a5c47f1b, a23647f41, a8ef897ac, b23dff00c, b73070182, cc674b300,
  de963f178, f7e8e3040: NA/I - their MTP/DFlash drafting internals on their drafter families; the draft-policy
  ideas (thresholds, row counts) are captured by PR 2037/2005 in the PR table (I).

### D2-conversation-store (65) - conversation cache / park / evict / admit / sleep-wake

Hashes: 017639cd6 04b4678f5 053587fe5 058cbcf25 074b9944e 080140f5e 09a3c0205 10295bc85 10594c01e 1331e315f
166e4f382 170093101 222838401 243c4ea56 2d72ed7e7 380e45736 38ea5c0d4 3ce6864b4 459c4dd36 49b2c9f08 49c65818e
4e58ae27c 53e408595 54c28db7b 56d226382 5b0e76df7 5c0a49d57 5d2ec63b3 5f10d59ec 605f2c532 684501a2e 6b00bf090
6d8073b6d 72595d4c6 728f65b0e 76e8077e3 77e6816de 78463e31d 78ef2d13f 7c025f396 83097431c 8ea3f01dd 927977cab
92f9fb739 a01019be7 a0ebf1ce2 a2f6dc655 a6199deee b4b17e31e bb930d964 bc0d54040 bc811e112 c1ecc085e c24106419
c706c1a58 c9afa0453 cdeaee24d cfcf7eb4f d23b17733 d28fccb81 d3044af65 e363fbbbc e7f85669b fdb5e2989 ff4268e35

Row verdict: the largest stream - conversation/park/evict/admission policy, sleep-wake, telemetry. Our
conversation cache, eidle_tick park/give-way (2729cb7a2's first-sighting rule) and elastic slots are the twins;
most items are policy tuning on their store = NA (their eviction knobs, their telemetry) or I (policy ideas). The
actionable ones:

- 76e8077e3 (page-lock parked K/V) + the Mayank park-lock series (10295bc85, bb930d964, 49b2c9f08, 6d8073b6d,
  380e45736, 080140f5e, d23b17733 and neighbors): P #10 (the memhold port's flagged follow-up feature, landing
  upstream; measured major-fault reduction on conversation switch).
- 243c4ea56 (admit behind busy pinned), 6b00bf090 (400 with pool reason), e363fbbbc (lone slot ranks swaps),
  1331e315f (solo decode windows round), cfcf7eb4f (slot 0 yield): I - admission/arbitration policy ideas; our
  give-way/slot-0 work (int134b) covers the class; re-check during #9's audit.
- 017639cd6 (#1725), 54c28db7b (#1751), b4b17e31e (#1750), 8ea3f01dd (#1754), 074b9944e, 72595d4c6, 83097431c
  (#1933): 1207-classified, landed.
- Remaining (~45): NA/I - their store's internal policy/telemetry; no twin action.

### D4-serve (26) - serve layer

Hashes: 03646dfc5 037047cb9 24ce80286 27bfbefa5 357dbf798 402bcdfc1 4d6b72839 69fa5a204 6d5289463 72d43c17c
7792b906c 7dc598c64 8636be73d 8cb307526 90b729fac 9914c2e79 9e220b120 a5d2b0d73 b83bb33b6 d744fcb16 de2a5a0bb
e4c59959f e7d974ec8 eba93a4e3 ecc9c8811 f33f65a41

- 8636be73d (--thinking-max-codeblocks) - P #8.
- 72d43c17c (#1994, thinking temperature) + PR 1888: I - per-block temperature for thinking; our sampler has no
  thinking-block temperature split. Feature, exact within the sampler's existing math.
- 7792b906c + 9e220b120 (merges of serve-reading-race-complete): A - a serve reading-race fix stream; fold into
  the #2 audit (same pump/reading family).
- 037047cb9 (#1967), 90b729fac + 24ce80286 (ScriptGuard), eba93a4e3 (#1747), 27bfbefa5 (#1044), de2a5a0bb
  (Vadim): 1207-classified, landed.
- 4d6b72839, d744fcb16 (cvec=0 class): A - output-shape guards; check our loop_guard coverage during #8.
- 357dbf798, 69fa5a204, 7dc598c64, 6d5289463, 9914c2e79, a5d2b0d73, e4c59959f, 03646dfc5, 402bcdfc1, 6d5289463,
  8cb307526, f33f65a41, e7d974ec8, ecc9c8811, b83bb33b6, 9e220b120-except-noted: NA/I - their serve internals
  (their request pool, their console); no twin action.

### E-grammar (2)

Hashes: c6a350c52 (#1148, grammar allow-masks as uint32 bitsets end-to-end), 1acf3a775

NA - we run no constrained decoding / grammar sampling. (Recorded for completeness; if we ever add grammar
constrained decoding, #1148's bitset packing is the reference.)

### F-start-plan (31) - start planning / memory accounting / platform

Hashes: 096440a13 0a6aa26bb 237fa5caf 33a369a34 403d67957 420365dbb 4b9700c3a 53ce71ac3 645385e43 662402977
6add595e0 7e6b7a851 859069dc5 87efae621 8945de9ca 8a16349bb 9a2723863 b22da8766 b39865312 b3faf3b8e b5ca4d623
c559aab08 c87af74a3 d02fb7c0c d1ee61e0a d46cde726 e5550a146 eb80f6acc edd6adeff f61c39009 fe0970876

- 645385e43 (vram_reserve.hpp) - P #7 / ALREADY-HAVE class (bug-class-3; see above).
- 8a16349bb + f61c39009 (#1670, unified gpu_mem_info + cgroup-aware free) - P #5.
- e5550a146, 4b9700c3a (#1775), 859069dc5 (#1770), 237fa5caf (#1788), 03e897d4d-cross-ref - P #9 family
  (settle/loan/commit-headroom; #1788's commit-charge note has no Windows-counterpart twin in ours - audit note).
- b39865312, d46cde726, fe0970876, 7e6b7a851 (the stack-limit series): A - bug-class-4 adjacent (Windows build/
  setup stack limits); fold into the #2 audit's build-side half.
- 0a6aa26bb (#2069, startup banner draft facts): A - check our server.py banner reports draft settings (PR-table
  cross-ref).
- 8945de9ca (#1822): 1207-classified, landed.
- 403d67957 (Arm64 thread_siblings): NA - no Arm64 Linux card in our fleet (the Mac M2 runs Metal, not their
  Arm64 CUDA path).
- 53ce71ac3 (host VMM mapping), 420365dbb (vmm cleanup), c559aab08 (#1821, VMM CUresult): A - our VMM KV path
  (kv_elastic_vram, vmm.hpp) was touched by int-135; re-check the cleanup/CUresult handling during #9.
- 33a369a34 + 6add595e0 (#1811/#1812, probed link): NA/I - their link-probe; our probe family (saguaro.py setup)
  is separate.
- d1ee61e0a (absolute_path), 9a2723863 (NVML power), b22da8766 (#1924, watchdog memory source), 9642e1255-
  cross-ref, 096440a13, 662402977, 87efae621, b3faf3b8e (#2089 - a JSON run config for Qwen3.8-Flash-Next; we run
  Flash-Next in QFN - reference for our config files), b5ca4d623, c87af74a3, d02fb7c0c, eb80f6acc, edd6adeff:
  NA/I - their start-planner internals on their plan shapes; b3faf3b8e is reference (Flash-Next config).

### G-cpu (1)

Hashes: 0b6f75798

I - NVFP4 gate/up fuse on AVX-VNNI-INT8 (up to 8 tokens fused). Our CPU expert path (src/ik2/ik2_cpu.cpp:142-232,
nvfp4_rows_avx512/avx/scalar) does fp32 FMA on unpacked nibbles - their VNNI-dot approach would CHANGE numerics
(int8 dot vs fp32 FMA). Measure first on the ik2 CPU lane; not a cherry-pick. (PR-table cross-ref: 2111.)

### H-deepseek41 (17) + STQ (15) - DeepSeek 4.1 / STQ trellis

H hashes: 02b525dd1 070e017d9 09541494d 214d9cbbe 2ae7d08cb 2c415f317 3d58b4af5 45f3040a6 5ab675d10 5d20f69ba
7ce91abeb 84c56ecac a6370151b a986d3ee4 d36ecbb52 d3b5198ac e0fd9682c

STQ hashes: 513f73986 5e3506f9e 6299e9b7c b72583b9b b88ebb5c3 bfa7244ca c117f18ba c54e75a0a cbc3d462e ce1663142
ce4d45dbf cf9a5eafb e3d25c4c0 ee6cde1f5 f7af3ac04

Row verdict: we run DS4 (src/ds4, ds4_kernels) but NOT DeepSeek 4.1, and the STQ trellis format remains LICENSE
UNVERIFIED (see the license section). Therefore:

- All 15 STQ commits (v8 STQ PAIR1 decode/prefill b72583b9b, exl3_expert_grouped_v8 6299e9b7c, streaming
  converter, CPU stq_pair_avx2 ee6cde1f5, docs bfa7244ca, tests cf9a5eafb/e3d25c4c0/513f73986/ce4d45dbf):
  IDEAS ONLY - no port until the beamivalice/sushi license question (1207's stance, unchanged: the landed commits
  carry no attribution; PR 1887 is the open PR carrying the same format).
- H-deepseek41: NA (a model we do not run) except 070e017d9 (#1824) and 3d58b4af5 (#1898), 5ab675d10 (#1769):
  1207-classified, landed; and 2c415f317, 84c56ecac (q6k_vhead wide tiles - also PR 2042): I for the DS4 family
  only if a DS4.1-class model ever enters the fleet. The exl3/expert-grouped work is STQ-coupled - same ideas-only
  stance.

### J-convert (8)

Hashes: 222347ac4 (#1828), 38ce35158, 50ec80224, 5c016e051, 7c70918eb, cb62d599c, d4a8ea853, dcdff1336

NA - converter work on their pack formats (their GGUF/native layouts); our conversion path (tools/, setup) is
separate. 222347ac4: 1207-classified, landed.

### K1-split-pipeline (39) - layer-split / multi-GPU pipeline

Hashes: 0a5bb1a47 10959cc12 110b0f4c5 142c56445 192cee08e 2aa086464 33414bf37 35b836a3f 371db1ead 4117a1a2c
41410d451 570daa136 5ad7d1b7f 5b433ef09 5b482db39 623c46456 6476106d6 67ebb7ed2 6900f5037 7b0a6fa38 89733aa35
8e55837ef 9560126c1 98c954d6e 9ce59b1a7 ae9154acf aff8e78d4 b06976ad5 b844b9cac b8a79054e bacdb7b3c c8cd6598a
c982723c9 d5bd75a4f e1ba14fd4 e285a3d69 e566e330d e68754bb0 ea5934633

Row verdict: their layer-split pipeline (multi-GPU expert/layer split with their plan shapes). We have split taps
(bl36) and peer_experts.hpp (reserve_mib/max_slots - engines/qfn/include/strata/core/peer_experts.hpp:43-45), but
not their pipeline. Most items NA (their split plan internals); I for the concept on:

- 2024-peer-copies (PR table) is the live version of the idea worth borrowing (coldest-expert copies into a
  peer's spare room); our peer_experts.hpp is the twin to audit against it.
- 192cee08e, 9ce59b1a7, e1ba14fd4: NA (docs for their split).
- Remaining (~33): NA - their split pipeline internals; no action without a multi-GPU plan change (none queued).

### L-vision (12)

Hashes: 04fc8c1a2 0c818a152 116020ea5 (#1840), 2b38eca84, 434428f1b (#1921), 5b79371eb, 68d136eae, 6efba3c36
(#1769), 7079e61fe, a9bb3f963 (#1912), cabcdfe8e (#1837), e36330e8c

Row verdict: vision stream (leo's series: mixed text+image prefill chunks, encoder card pinning). Ours: vision
exists (bs1 item 9's min_tokens port, 1af92e583, in HEAD; the --vision-gpu card pin from bl52, in HEAD -
server.py's vision_plan/qfn_engine.py's vision_env read the pin). 116020ea5, 434428f1b, a9bb3f963, cabcdfe8e,
6efba3c36: 1207-classified, landed. 5b79371eb (coalesce interleaved text/image blocks into mixed prefill chunks):
I - a scheduler idea for our vision prefill; no action queued. Remaining: NA (their encoder internals).

### M1-windows (11)

Hashes: 276eb42da 458da574b 516d7ade4 6ffcb92b3 720f7f35c bd429d755 bfc632c4e c9b7991e5 d14d3c7bb e610eddca
f23c76d3e

Row verdict: the bug-class-4 stream.

- 720f7f35c, c9b7991e5, bfc632c4e: P #2 (the pump-thread/pipe-close deadlock class; our server.py carries the
  same shape).
- 276eb42da, 458da574b, bd429d755, f23c76d3e: A - Windows build/setup fixes (engine probe, NTSTATUS decode class);
  fold into the #2 audit's build-side half (our 1.3.5 Windows work is new).
- 516d7ade4, 6ffcb92b3, d14d3c7bb, e610eddca: NA - their test fixes on Windows runners (our CI differs).

### M2-ci (5)

Hashes: 033c07c87, 3eccba845, 6ead9e38c, 889c97f7b, 951b27bb2 (#1531, registry)

NA - their CI/registry machinery; our CI is separate. 951b27bb2: 1207-classified, landed.

### N-docs (2)

Hashes: 5bf3188d7, dcea96914

NA - docs for their split/pipeline.

### O-tests (3)

Hashes: 4643767e7, 9642e1255, feb09230c

I - 4643767e7 ("the prompt-attn parity fails non-finite kernel outputs, with a mutation to prove it"): a mutation-
proved parity test pattern - worth borrowing for our kernel parity gates (the #4 audit's parity harness is the
place). 9642e1255 (Vadim), feb09230c: 1207-classified, landed / test-internal.

### P1-web-i18n (15)

Hashes: 1b8ac6954 2967ef965 4094c68cb 44eb7c49c 4a16bd4cc 51e6d49ae 5db8ad1a5 8487f5535 8aef98275 91a79bff4
a26a40e8b bfbb04975 c3c545a71 ebb7c55a8 fcc315e70

NA - their web console (i18n, rate labels, layout); we have no twin web console. Reference only.

### Q1-community (48)

Hashes: 03718b9a0 043785b17 079c8bf7e 086032272 0ef418821 132837aa4 18cd50476 1a0d25d54 2176a90b5 2c7b02cad
36ce9ad1c 37d6a756d 38b93d383 391c7acf1 3a05eb26c 3ad16e701 3d7df725d 4d96e8357 53000a601 56960f593 58bbdb1c8
58e9a7c57 5e81bd80a 6002264c5 720ab1087 74b0dd143 79f80a177 91d766263 9510bba66 a3239b007 a46c713fd ad1fcf79c
afa463175 b047232d4 ba49bd7eb c25a5b987 c64aa23d6 cea418100 d8718fe77 d96e753ea da5506e6d dd5eb4251 de82ac0e4
e5d7e04b7 eb92b199b f88eaabe0 f991cd6df fbbb79e2f

NA by policy (1207's stance, unchanged): community run configs and per-card notes (Gemma-4, Qwen3.8-Flash-Next,
RTX 5070 Ti Windows runs, etc.) - reference material for the roadmap and for per-card expectations, nothing to
port. b3faf3b8e (#2089, Flash-Next JSON config) is cross-noted in row F as reference for our Flash-Next config.

## The open-PR table - 67 PRs opened since 2026-12-07

10 were classified in 1207 (cross-referenced, not re-classified): 1713, 1739, 1740, 1753, 1766, 1778, 1781, 1782,
1820, 1829. The other 57 are new; bodies read are marked, the rest "(title+branch)" per the plan's allowance.
Verdict codes as above; #N = top-10 rank.

| PR | Author | Verdict |
|----|--------|---------|
| 2142 MXFP8 peer-mode | LGxNDaRY-GeekedOutAi | NA (MXFP8 sm_89+/120) |
| 2141 hc8 wide read | rezin77 | NA (their hc8 kernel) |
| 2139 docs KV KLD | giveen | reference |
| 2129 slots from all pool replicas | MarrasFederico | NA (their request-pool replicas) |
| 2125 docs RAM guard Windows | NightShadeHuD | reference (#2 audit, build-side) |
| 2123 settle before checkpoint restore | parano666 | P #9 (body read; 8 lines, slots.cpp) |
| 2122 docs CUDA bin\x64 + --python | NightShadeHuD | reference (#2 audit) |
| 2121 community Gemma-4-12B config | alzh0 | reference (Gemma4 roadmap) |
| 2118 DFlash2 gqa_warmup | saddestmartian | NA (DFlash2 is theirs) |
| 2112 preload test wait | xyehya | NA (their test) |
| 2111 NVFP4 AVX-VNNI fuse8 | giveen | I (changes ik2 CPU numerics; measure first) |
| 2103 slot_drafts thread sync | EeGrkn | A (body read; audit our cross-thread serve state) |
| 2098 gdn_fold batch rounds | Albin0903 | I/NA (feature; #4 audit covers independence) |
| 2094 HY4 L3 worker affinity | MarrasFederico | AH-class (body read; hy4_lane.cpp:73-80/:219/:592 already reads sched_getaffinity(0); audit only) |
| 2090 conversation-cache-total-mib | zohaib-a-ahmed | P #10 (body read) |
| 2088 WSL2 pinned fallback | Lkkisme | AH-class (body read; layer.cpp:628-634 has the fallback; check token_embd half) |
| 2086 runtime Pi-LoRA L39 | Albin0903 | NA (feature, model-specific) |
| 2078 park-after-busy | fritskarl | I (D2 policy; complements our eidle_tick/giveway) |
| 2077 Q4 reserve 544 MiB | xyehya | P #7 / AH-class (body read; +92 slots, 435.9->450.8 on 16 GB) |
| 2072 CI review rule | sha224 | NA |
| 2069 startup banner draft facts | airworlds44 | A (body read; check our banner) |
| 2063 PLE warm on calling thread | jkonieczny | A (body read; our warm is synchronous at prefill.cpp:1539/:1824; audit async sites :3780/:3828/:6281) |
| 2053 GSQ-RCO convert | BartWesthoff | NA (conversion) |
| 2050 gdn_fold solo | xyehya | I/NA (feature) |
| 2047 attn v3 transpose | asto18089 | NA (their kernel) |
| 2042 q6k_vhead wide tiles | HyacinthLo | I (DS4 family only) |
| 2040 attn v3 q40 pipeline | asto18089 | NA (their kernel) |
| 2039 tool string choices unions | Prem5123 | NA (no constrained decoding) |
| 2037 batch draft threshold | xyehya | I (draft-policy idea; audit during #9) |
| 2035 pipelined GDN window reductions | StephM10 | I (perf; audit ours) |
| 2027 bench community-dir | NightShadeHuD | NA (their bench) |
| 2026 tokenizer import at start | NightShadeHuD | A (body read; check our start-time tokenizer check) |
| 2024 peer copies coldest experts | mkriz | I (peer_experts.hpp:43-45 is the twin; audit) |
| 2022 batch MTP draft passes | xyehya | NA (their MTP batching) |
| 2021 diagnostics #1577/#1942 | fukc-gihtub | NA (their diagnostics) |
| 2018 agent skills marketplace | GamerDubz | NA |
| 2011 park-due-on-idle | Schumi08 | I (D2 policy) |
| 2005 batch MTP draft rows | xyehya | NA |
| 2004 verifier main stream priority | xyehya | I (audit our stream priorities) |
| 1999 int8 KV finite hold | OnMoGa | P #1 (body read; both our int8-KV paths verified unguarded) |
| 1996 console decode rate label | airworlds44 | NA (their web) |
| 1988 split VRAM budget | LittleYier | NA/I (split) |
| 1986 qsa-mid IQ3_S | Lkkisme | NA (their QSA) |
| 1981 idle-slot cache metrics | airworlds44 | I (our metrics) |
| 1944 streamed park disk tier v2 | Schumi08 | I (D2; complements memhold port) |
| 1897 LoRA runtime v1 | daysus | NA (feature) |
| 1895 MTP layer splice convert | yszhangit | NA (conversion) |
| 1890 Gemma4 multi-GPU | nnraiden | reference (Gemma4 roadmap) |
| 1888 thinking temperature | suzuri-lollipop | I (body read; landed as 72d43c17c - D4 row) |
| 1887 STQ v8 PAIR1 | florian862-art | IDEAS ONLY (license unverified) |
| 1862 disk checkpoints until eviction | Michionlion | I (D2) |
| 1859 thinking phrase loop | mikailcolak | P #8 (companion to landed 8636be73d) |
| 1857 ram/vram budget CLI | L3tum | I (body read; large; vram_late covers the reserve; 6950XT-only tested) |
| 1850 DFlash2 draft graph | ahostbr | NA (DFlash2) |
| 1848 CI quality gates | giveen | NA |
| 1845 looped adapter | boernerpascal | NA (model feature) |
| 1844 df2_section | saddestmartian | NA (DFlash2) |
| 1713/1739/1740/1753/1766/1778/1781/1782/1820/1829 | various | 1207-classified (see that report's rows) |

## License position per source

- **basalt core + contributors:** MIT (the repo's LICENSE), credit in NOTICE.md - 1207's position, unchanged.
  Contributor commits (GoodSlopBadSlop, Mayank, Vadim, leo, florian862-art's non-STQ work, etc.) landed under the
  repo's MIT by upstream's merge policy; we credit basalt as a whole.
- **STQ trellis (15 commits + PR 1887, florian862-art):** LICENSE UNVERIFIED - ideas only, 1207's stance
  unchanged. 1207 recorded that PR 1793 credits beamivalice/sushi; the landed STQ commits (b72583b9b and
  neighbors) carry NO attribution in message or tree (verified by grep this session), so the provenance question
  is unresolved and the format stays behind the ideas-only fence - including the CPU stq_pair_avx2 lane
  (ee6cde1f5). Same for **Gyro** (PR 1782, still open, BleynChannel): ideas only per 1207.
- **Community configs (row Q1, 48 commits + PR 2121):** config files under the repo's MIT; reference only, nothing
  ported, so no separate license question.
- **No Apache/unlicensed file** appeared in this delta beyond the STQ/Gyro fence above.

## Tests run

None - REPORT ONLY, per the plan (no builds, no GPU runs, no test modules). The verifications behind the
classifications are reads: git log/show/diff over scratch/basalt, `gh pr view` for the 10 bodies (scratch/prs/),
and greps over our tree at HEAD 39e2655b4f - specifically: kv_q8.cu:54-60 (no finite hold), glm_lat8.cuh (no
inf/isfinite/65504), spec_prob.hpp (Leviathan rejection exists, MTP-only), hy4_lane.cpp:73-80/:219/:592
(calling-thread affinity mask), layer.cpp:628-634 (WSL2 host-register fallback), prefill.cpp:1539/:1824
(synchronous warm) and :3780/:3828/:6281 (async sites), server.py:1901/:1978/:1971/:2158/:2172 (pump/kill),
loop_guard.py (periodicity/tool-repeat/stops), qsa_select.cu:2296 (device-attribute gate), native_mmvq.cu
(MAX_NCOLS=8), ik2_cpu.cpp:142-232 (fp32 FMA nibbles), ik2_main.cu kv_grow (elastic tier-take), vram_late.hpp
(#1026 reserve, :199 small-card lower, :156 short_mib), pin_budget.hpp:9-18/:92 (soft/hard reserves),
image_arch.hpp (in HEAD, 30d4ac3c46), peer_experts.hpp:43-45 (reserve_mib/max_slots), session_dir.cpp/
conversation_file.cpp (no total parked-RAM cap), and scratch/basalt/src/prefill/q8_gemm.cu:552
(cuTensorMapEncodeTiled - the TMA gate that settles the Q8 int8-TC cluster as NA hardware).

## GPU list for the manager

None. No GPU was used, nothing is queued, and no classification below requires a card to act on. The two items
that would benefit from measurement if the manager ever wants them priced: the #4 audit's parity gates (burst-b1
windows) and PR 2111's VNNI numerics (ik2 CPU lane) - both listed as measure-first, neither blocking.

## Open questions

1. **Rebase the queued ports?** The seven saguaro/q1-port-basalt-* branches were cut before this window; upstream
   moved 439 commits. Before merging any of them, should they be rebased onto 651187983 (or left and merged as
  -is, conflict-risk be damned)? The #6/#9 audits overlap the robustness/sizing ports' files.
2. **STQ/Gyro license:** who verifies beamivalice/sushi's license and upstream's contribution stance? Until then
   the 15 STQ commits + PR 1887 stay ideas-only. (1207 left this open; it is still open.)
3. **Windows audit scope:** is server.py's pump-thread join-less close the only instance of the class, or do the
   engine-spawn paths (qfn_engine.py's children, the vision encoder process) carry the same shape? The #2 audit
   should say.
4. **"Landed since 1207" is an approximation:** the 20-PR list is a number-intersection of the 1207 report's
   prose with the delta's `(#NNNN)` subjects; 1207 classified 146 open PRs but numbered-extracted only ~160
   4-digit numbers (some are dates/hashes). A full cross-check against 1207's table rows would tighten it; the
   direction of error is conservative (under-counting landed PRs), so no verdict below depends on it.
5. **sm_80+ plans:** rows A1/A2/A-mxfp8-q8tc and the burst-b1 wide-window question all turn on whether any card
   in the fleet will ever be sm_80+. The hardware list says no (T4/P40/gfx1201/Metal); if that changes, A2's
   wide-MMVQ becomes the first port.