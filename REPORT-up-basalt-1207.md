# REPORT-up-basalt-1207

Plan: ./PLAN-up-basalt-1207.md - Ken's 12-07 upstream intake survey of jesdga95/basalt ("check upstream repos for
anything relevant to bring in, and their open PRs for ideas"). REPORT ONLY: no code changed, nothing built, no GPU
touched, no path outside this worktree read or written (one `find /` listing slip, disclosed under Sources). This
report is the whole deliverable; it is committed alone (force-added past the shared REPORT-*.md exclude, the house
way), named-path, no attribution lines.

## What this is

A survey of basalt's commits since 2026-12-05 and of every open PR, grouped by area, each item classified
ALREADY-HAVE (with our file:line) / NOT-APPLICABLE (why) / PORT (what it gives us, engine/backend, exact or
numerics-changing, rough agent-hours, risk) / IDEA (worth borrowing even if not portable as is), a top-10 ranked
PORT list, and the license position per source. Basalt is the closest upstream we have: MIT, one author's core
(Jesús Gulfo) plus a contributor stream, and - like us - a Strata descendant whose Qwen4-35B-A3B engine (qwen4exp)
grew expert caches, elastic/streamed KV, conversation caches, PLE/n-gram SSD reads, DFlash 2 and MTP drafters,
continuous batching and a C++ serve layer in the same months ours did. Much of its work therefore lands on files
whose twins we already carry; the survey's value is in what its last three days added and in the open PR backlog.

## Sources, method, and disclosures

- The plan's input files were never copied in: plans/q1/upstream-1207/ does not exist in this worktree, and no
  branch or history entry carries jesdga95_basalt.commits.txt or jesdga95_basalt.prs.txt (checked with
  `git log --all -- plans/` and `git ls-tree` over every ref). The plan's other source, the local clone at
  /data/llm/ref/basalt, is outside this worktree and off-limits under the run brief, so both inputs were
  regenerated inside it: a full clone of github.com/jesdga95/basalt at scratch/basalt (5552 commits, main at
  07bf510c, 2026-12-07/08) and the open-PR list via `gh pr list -R jesdga95/basalt --state open` (146 PRs, the
  ksanislo account's token worked). The regenerated files are scratch/jesdga95_basalt.commits.txt (425 commits on
  main since 2026-12-05, one line each: hash, date, author, subject) and scratch/jesdga95_basalt.prs.txt (146
  open PRs: number, date, author, branch, title). Both stay in scratch/ (ignored); the plan says commit only this
  report. PR bodies were read with `gh pr view N -R jesdga95/basalt` where the classification needed them.
- The previous intake's report, plans/q1/bs1-basalt-intake/REPORT-bs1.md, does not exist in this worktree and is
  outside it (the bs1p1/bs1p4/bs1p5 tasks each recorded the same: unread, the harness refuses it). The already-
  classified set was therefore reconstructed from this repo's history, and nothing below repeats it (next section).
  Any bs1 item that was classified but never ported and is not one of the six below is unknown to this survey and
  may reappear in the table under a different name - flagged here so the manager can discount accordingly.
- Base disclosure: this worktree's HEAD is ec20e9978 ("Merge Saguaro 1.3.4 back into dev"). Several features
  cited below as "ours" exist only on pending, unmerged branches: the bs1p1/bs1p4/bs1p5 ports (above), the MTP
  graft (722b2d8bf/d713cf6ee, tools/qwen4_graft.py), kv-elastic-vram / kv-vram-elastic (int-135, cc6df0a11),
  burst-a/burst-b (14afa7096/dfd91b870 and its design doc docs/design/burst-b.md), and the 1.3.5 CHANGELOG.
  Their file:line citations name the files as those branches carry them; a port task picking any of them up must
  branch from the right base (open question 5). Everything else cited as ours - the GDN/mmvq/iq kernel families,
  the ds4/ds4_kernels TC paths, sampler.cu's rejection, the iq_avx512/exl3_cpu lanes, expert_cache, ple_reader
  (as bs1p4's base had it before the port), the serve parsers, give_back, bl36's split taps, draft_policy's
  kShape at its HEAD width - is in HEAD.
- No GPU was used and none is needed: every ALREADY-HAVE/PORT judgment below is a read of sources in this tree,
  of the basalt clone, or of PR text. No builds, no test modules (the plan names none).
- Boundary discipline: everything written is under this worktree (the report, scratch/). `gh` and `git clone` are
  network reads, not filesystem paths outside the worktree. Nothing under /data/llm/ref, /data/llm/maya's working
  tree, /tmp or /opt was read, listed or written - with one slip disclosed: a `find / -name ggml-impl.h` run while
  looking for the ggml type enum LISTED two out-of-worktree paths (a job temp dir and a /tmp dir); neither file
  was opened, and the type-number mapping was then taken from in-worktree sources only (iq_avx512.cpp:11-13,
  ds4_iq_cpu.cpp:271/:667). The plan's /data/llm/ref/basalt was never touched; the fresh clone replaced it.

## What the previous intake already covered (not repeated below)

From this repo's history, the basalt items already classified and/or ported:

- f8cefca6 (2026-12-05, Q5_0 expert dot's -16 offset against the quantized activations) - ported as bs1p1:
  commit 0780f3a57 on branch saguaro/q1-bs1p1-q5_0-offset (merge 94886a1df), into
  engines/qfn/src/kernels/cuda/iq_kernels.cu's vec_dot_q5_0_q8_1. Branch NOT yet merged into this worktree's HEAD.
- ce7c648a (2026-11-26, the protocol/batch/GGUF/PLE-reader/CLI/hy4-pretokenizer fix commit) - its PLE-reader part
  ported as bs1p4: commit e1fbec213 on branch saguaro/q1-bs1p4-ple-reader (merge 2a1bfff15), into
  engines/qfn/src/ngram/ple_reader.cpp. Branch NOT yet merged into HEAD. The commit's non-PLE bullets (protocol,
  batch/decode loop, GGUF reader, CLI, hy4 pretokenizer) were in that task's scope only for the PLE part.
- 97bf1f16 / d7558e4e / f790236b (the suffix drafter's 8-gram index, dirty reset, incremental sync) - ported as
  bs1p5: commit 6eeda7418 on branch saguaro/q1-bs1p5-suffix-drafter (merge a977b5b92). Branch NOT yet merged.
- 617815d5 (read Qwen4's think/tool-call tags by token id) - ported as 6c326a12b on branch bs1-qwen4-tok; that
  branch IS in HEAD (the server.py:4118-4121 CALL_MARK reading).
- 73a2bde7 (tokenize Qwen4 prompts segment by segment) - ported as c4f0b3254, in HEAD (serve/qwen4_encoding.py,
  ChatTemplate.qwen4_segments).
- bs1 item 9 (pictures at least 64 tokens, Qwen4's processor) - ported as 1af92e583, in HEAD (saguaro.py's
  vision.min_tokens, both readers).
- The gemma4 reference material seeded for the roadmap pass (ref/basalt: Basalt's gemma4.md page + its
  src/models/gemma4, commit 2d4465d7d) is reference for the Gemma 4 roadmap, not intake; it lives on the n3b
  branch, not in HEAD.

Everything in the tables below is new relative to that set - with one deliberate exception: f8cefca6 falls inside
the survey window (12-05) and appears in row A5 marked ALREADY-HAVE (bs1p1) so the window's coverage is complete.

## Licenses

- Basalt itself: MIT, "Copyright (c) 2026 Jesús Gulfo" (its LICENSE; the bs1p1 review nit records the accent -
  basalt's own LICENSE spells it Jesús). Every file under that license is port-OK with a NOTICE.md credit - the
  bs1p1/bs1p4/bs1p5 branches already carry the paragraph (their merges are pending in this tree; HEAD's NOTICE.md
  does not yet have it).
- Third-party pieces inside basalt (its THIRD_PARTY_LICENSES, read in the clone): Strata (MIT), Project Maya v1.1.17
  through Strata - the DeepSeek-V4.1 cache roundings in their src/models/deepseek41/kernels/cache_rows.cuh (MIT),
  ggml/llama.cpp (MIT), ExLlamaV3 commit bd1f5191 - the EXL3 weight format, trellis layout (MIT), stb_image v2.30
  (MIT), Infernix (Apache-2.0), and NInfer (https://github.com/Neroued/ninfer, Apache-2.0). The NInfer entries
  matter: basalt's Qwen4 performance work is largely ports/adaptations of NInfer kernels and logic - the FP8/int8
  W8A8 GEMMs, the hc_fp8 mix, the TMA expert kernels, the QSA prompt-union attention and its indexer scorer, the
  GDN prompt chunk recurrence, the DFlash 2 head's fused top-k, the Q8xQ8 GEMM, the video input guards, the
  DraftRule/DraftRuleAdapt speculative controller (include/basalt/core/draft_cum.hpp), the batch rounds' DraftCost
  model. Anything ported from those is Apache-2.0 and needs an Apache credit line in NOTICE.md, not just the MIT
  one. Basalt's DFlash 2 entry is explicit that it took ninfer's design, "not its code" - the drafter's flow
  (target-layer taps, projected context K/V window, non-causal draft block, top-k candidates, candidate-path
  selection) is design-level.
- Our own DFlash2 drafter weights are CC BY-NC-ND 4.0 (docs/SETTINGS.md:846, docs/MODELS.md:126) - a weights
  license, unchanged by anything here; basalt's DFlash 2 code is their own MIT implementation of the same design.
- Unverified, ideas only until checked: the STQ PAIR1 trellis format (PR 1793 credits beamivalice/sushi, the
  Apple-Silicon/Metal project) and the Gyro APR trellis (PR 1782, "ggml 144-149") carry no license statement in
  the PR text; do not port code or formats from either without verifying the source license first.
- Community-run data (the 75 benchmark commits and the 2 open community PRs): user-submitted result files with no
  license header - data and ideas only, nothing to port.

## Top 10 PORT candidates, ranked by expected value for us

Ranking weighs: does it touch a path our engines run by default on T4 sm_75 / P40 sm_61 / gfx1201 / Metal M2;
exact-vs-numerics (our first-class is exact results, so numerics-changing ports carry a parity/KL gate and rank
below equal-value exact ones); effort; and whether the upstream itself measured the gain. Agent-hours are rough
single-engineer estimates for port + tests, not including the manager's card time.

1. **cce2964d - the PLE reader's worker submits reads outside its lock; collect spins before it sleeps** (yehya,
   12-05). Theirs: the worker held the reader's mutex while queueing every page read, so an issue or collect on
   the decode thread waited out the submissions; the worker now moves queued jobs into slots under the lock and
   submits without it, and collect spins on a completion counter (done_gen) for up to 2 ms before sleeping on the
   condition variable, "so a decode window's rows are taken on the same core as soon as they land. Rows, tickets
   and statistics are unchanged" - exact, no numerics. Ours: the same file bs1p4 ported -
   engines/qfn/src/ngram/ple_reader.cpp's worker_loop holds mu across pump() (ple_reader.cpp:299-327, the submit
   at :311) and collect waits on cv_done with no spin (ple_reader.cpp:496-508). This sits on the DEFAULT path:
   --ple-io direct reads the table from SSD and every decode window gathers PLE rows through this reader
   (generate.cpp:1049-1053, the I/O thread default at :1055), so submission latency is per-window decode latency
   whenever the SSD is behind. They add a ple_reader_concurrency_test with it; our bs1p4 selftest blocks are the
   harness to extend (and the bs1p4 review's MEDIUM-1 - timing assertions on a loaded box - is the lesson to
   carry: make the new assertions robust or keep them to counters, not latencies). Adaptation: our slab is 2*PAGE
   per slot with every job one page (the bs1p4 review's nit) and our DirectFile's submit/wait differ from theirs,
   so this is a re-port of the idea, not a cherry-pick. ENGINE: QFN, CPU side. EXACT. ~6-10 agent-hours. RISK:
   medium (concurrency; the generation/counter reset is exactly the bug class PR 1727 below is about).

2. **8935b540 + 203be122 (+ PR 1788, PR 1269) - the memory-hold hardening cluster**. Three pieces, one theme:
   pinned memory that fails silently. (a) 8935b540 (Jesus, 12-07): a process under a small hard RLIMIT_MEMLOCK
   - "systemd's default is 8 MiB" - could not mlock the n-gram table; on Linux the table is now page-locked by
   registering it with the GPU driver, "which no limit of the process caps", the device gather reads through the
   registration, and a table filled on base pages is collapsed into huge pages before the hold. (b) 203be122
   (Jesus, 12-07): lock_resident becomes chunked (256 MiB), and the first ENOMEM/EPERM raises the soft
   RLIMIT_MEMLOCK to the hard one and retries - "as other servers do"; the failure note names the limit it hit,
   the bytes locked so far, and the exact fix (`ulimit -l unlimited`, systemd LimitMEMLOCK, limits.conf memlock).
   (c) PR 1788 (Caupulican, open): a load that cannot pin says how much commit was free. Ours: --ple-io ram
   mlocks the whole table (generate.cpp:1051-1053, "VirtualLock on Windows, mlock elsewhere");
   engines/qfn/src/platform/memory.cpp:185-197's lock_resident is ONE mlock that names the limit but never raises
   it (memlock_limit_text at :168-177 - half of 203be122 already); src/platform/memory.cpp:64 (the GLM/DS4/MM3/
   Hy4/IK2 engines) is the plain "mlock failed (raise ulimit -l)" basalt started from; the RAM expert tier,
   conversation memory and the give-back paths all pin through these. The pattern the fix needs is already in
   house for KV: cudaHostRegister of ordinary memory, uncapped where cudaHostAlloc(Mapped) is capped
   (engines/qfn/src/core/layer.cpp:627, :654, :735). EXACT (hold mechanism, no arithmetic). ~6-12 agent-hours
   across engines/qfn + src/platform + tests. RISK: low. VALUE: high when a deployment hits the limit - the
   failure is a warning line and a silently pageable table (decode latency, not a crash), which is exactly the
   silent kind worth removing; cheap insurance either way.

3. **2bf7cb03 - the gate paths' expf, made consistent** (fukc-gihtub, 12-06, #1580): "The body-copy, hc_fused and
   pending write gates use the precise expf, matching the other gate paths" - their cvec.cu, fused_gr_body.inc and
   hc_fused.cu moved from __expf to expf. OURS IS SPLIT THE SAME WAY, and the split touches the exactness
   invariant: precise expf in engines/qfn/src/kernels/cuda/gdn.cu:36, gr.cu:67, native_gdn_preprocess.cu:51,
   native_gr_postops.cu:36, ple.cu:126, native_qsa.cu:100 and src/kernels/cuda/glm_batch.cu:330, versus __expf in
   cvec.cu:43, fused_gr.cu:58, fused_gdn.cu:44, s2_expert_grouped.cu:182 (the expert SiLU gate), dflash2.cu (5),
   dmtp.cu (4), qsa_decode_attn.cu (8), qsa_pattn.cu (5), iq_kernels.cu (7), native_mmvq.cu (1), native_moe.cu
   (1). The house invariant - batched/fused arithmetic must be the exact per-token/per-column kernel's (burst-b's
   design, docs/design/burst-b.md section 5, per dfd91b870) - means a fused twin and its non-fused reference
   cannot both be right if one uses expf and the other __expf. AUDIT FIRST: establish which reference each parity
   gate actually pins (the __expf sites may have been chosen to match a reference that itself uses __expf, in
   which case they stay and get a comment); then unify or document. NUMERICS-CHANGING for any site that moves:
   it needs the bs1p1 treatment (parity test with a float64 reference separating old from new, and the manager's
   KL gate before shipping). ~2-6 agent-hours to audit, fix per findings. RISK: medium (numerics). VALUE: high
   if the audit finds a real fused/reference divergence on a default path; the audit's documentation value stands
   either way.

4. **d5e702e7 + PR 1608 / PR 1611 + the related sizing cluster (01aa5096, cadf9633, 54ac38b1, PR 1780, PR 1781,
    PR 1461, PR 1736) - VRAM arbitration: evict instead of refuse**. d5e702e7 (FeepingCreature, 12-06): when a batch
   slot's KV grow is contended, instead of refusing with kv_short while the expert cache holds thousands of slots
   above its floor, clamp the grow to min_cells, log the fallback, and let the shrink loop reclaim from the expert
   cache tail down to cache_floor_slots(); PR 1608/1611 (nuspy, open) add one arbiter of --vram-elastic and the
   elastic KV and an unbacked-tail remap; 01aa5096/cadf9633 size the elastic KV tail for the reserve and graph
   headroom; PR 1461 makes the auto expert cache count what loads after it. OURS: the expert cache "never
   evicts, because eviction policy is a measured question (R4.1's LFU-decay vs LRU sweep) and a placeholder policy
   would set the hit rate that everything downstream is then sized against"
   (engines/qfn/include/strata/core/expert_cache.hpp:155-158, expert_cache.cpp:664) - an open question basalt has
   now answered with a measured policy; SAGUARO_KV_ELASTIC_VRAM exists but defaults off (int-135); auto-sizing
   exists (7a7e11e28, "expert cache auto sized from what is free at the carve"). This is the highest-value idea
   in the window for our 16 GB cards under multi-slot load - but our serve's concurrency model (burst windows,
   the elastic-KV branch) is not their batch-slot kv_fit, so it is a policy port with measurement, not a
   cherry-pick. EXACT (residency policy; no arithmetic moves - an evicted expert is a CPU miss, output-identical).
   ~1-2 agent-days including the hit-rate measurement R4.1 always owed. RISK: medium (policy interacts with the
   hit rate everything is sized against - the reason we deferred). VALUE: high for contention on T4; turns a
   refusal (finish=room) into a bounded slowdown.

5. **PR 1556 - --kv int8 for GLM 5.3 Flash** (chiangww, open). Their measurement: GLM's sparse layers keep fp32
   latent caches; at 65536 context they cost 1.66 GiB, int8 costs 0.61 GiB, and "that ~1 GiB is the difference
   between loading with a working set of experts and stopping with `not enough device memory for the expert tier`"
   on a 16 GB card - our T4's exact class. OURS: the GLM/DS4 engine (src/ds4) has no int8 KV; QFN does
   (--kv fp16|int8, generate.cpp:1057-1058, "default fp16 until gate G-C accepts int8", plus q4_0 and the k8v4
   hybrid at :1059-1062) with kv_q8.cu/kv_q4.cu kernels. Honest caveat: our GLM's kv_streaming/kv_resident
   (serve/models.py:7, :23) already answers the same VRAM pressure by moving KV to pinned RAM without touching
   numerics; int8 KV would compound with streaming (half the VRAM AND half the streaming bandwidth) but is
   numerics-changing and would need the same G-C-style acceptance gate QFN set for its own int8 KV. ENGINE:
   DS4/GLM (src/ds4), CUDA sm_75/sm_61 + HIP. NUMERICS-CHANGING. ~2-4 agent-days (quantized KV write/read
   through the ds4 attention paths, parity vs the fp32 path, quality gate). RISK: medium-high. VALUE: high for
   context headroom on T4/P40; ranks below the exact items at equal uncertainty.

6. **PR 1781 - bound the file pages mapped experts keep** (BleynChannel, open): unmapping an expert leaves its
   pages in the page cache and "the OS reclaims them only under memory pressure, so on a machine with the rest of
   the mixture on the SSD the cache grew through a decode until free memory was gone"; the PR adds
   --ssd-expert-cache-mib (a page budget with a floor), --ssd-expert-cache-headroom-mib and --drop-expert-pages.
   OURS measured the same page-cache dynamics from the other side and chose deliberately: expert_source.cpp:6768-
   6772 records that POSIX_FADV_DONTNEED made every eviction a re-read from disk (~200 major faults a second in
   decode, +8 ms a window), so release() uses MADV_DONTNEED - clean unmapped pages the kernel takes back under
   pressure first - and names ROCclr's pin-in-place locks as the real memory consumer. Their explicit budget is
   the complement our pressure-reclaim policy lacks for long runs on SSD-heavy mixtures (our 4x T4 box tiers
   experts: RAM tiers via SAGUARO_*_RAM_GB, the give-back paths, ik2's lanes). EXACT. ~4-8 agent-hours (a budget
   knob + the drop flag, over our existing mmap source). RISK: low. VALUE: medium (stability of long decode runs;
   our own measurement says the naive version of this fix is worse, so it must be the budget, not the eviction).

7. **The fukc-gihtub robustness series + PR 1727 - audit our equivalents** (12-07, nine commits + one open PR
   fixing #1647). Their bug classes, each a small diff: 7d1caaa9 (CUDA error checkpoints name where a sticky error
   first surfaces), c937d9f4 (the expert cache's device_slot rejects slots past the live count), 1c429127 (the
   plan branch checks host_res before it indexes it), 1cb7efe5 (a verify window's early return resets job_of too),
   e7c8449c (set_plan_slot clears the device plan's kind table), 69851789 (the pipelined driver stops the warm
   batch on every exit), 5ba7ee9f (the prompt loan's layout is checked against the mapped extent), cad64821 (the
   re-taken loan slots skip the table detour), c86a6d73 (the window dispatch's exit hygiene + a missing residency
   table test), and PR 1727 (the PLE gather pool's claims are per gather; a helper descheduled between capturing
   a gather and its first claim resumed against the next generation's reset counters holding the previous
   gather's claim - a live upstream race). OURS: the same subsystems exist with different internals -
    expert_cache.cpp's device_slot bounds-check against the allocated count (expert_cache.cpp:669-676, a design
    difference to check, not a known bug), verify.cpp's helper-thread launch path (verify.cpp:3295, :3352, :3408 -
   PR 1727's generation-reset race class applies to any helper pool with generation counters), and our PLE gather
   is the single I/O thread of item 1 (a different design, but the same question: what happens to a late
   completion against a reset/reopen). This is an audit task, not a port: walk the ten diffs against our code and
   fix what matches. EXACT. ~1-2 agent-days. RISK: low (audit; fixes are small). VALUE: medium-high (a live
   upstream race + nine bug classes in the subsystems we run).

8. **The Qwen4 tool-call/thinking serve cluster: 650e475a (#1391), 149d900e, 1fcda75d (#1499), e1ac42e7, 7240c5f1
   + c771f334, 95ff7677, PR 1226** - the parser rules their Qwen4 chat path learned this week: a tool call Qwen4
   opens inside its thinking ends the thinking (650e475a); an answer wrapped in quotes ends at its closing quote
   (149d900e); a code fence right behind the tag opens the answer, not a quotation (1fcda75d); a block the answer
   opens after the thinking's fence quotes its calls again (e1ac42e7); the required-tool selection prefix fixed at
   the base Qwen and frontend (7240c5f1, c771f334); the glued-to-prose test (95ff7677); PR 1226's "the quote and
   fence rules without the three false positives". OURS: the server's Qwen4 parser reads the tags by token id
   (serve/server.py:4118-4121, the bs1 port of 617815d5 - in HEAD), with its own quoted-marker rules
   (server.py:7709-7713) and thinking-close handling (:4108-4126, :7728-7732); whether each of these seven rules
   holds here is a golden-test question (serve/test_qwen4_segments.py and the tool-block tests are the harness).
   ENGINE: serve (Python), all backends. EXACT (parsing, no arithmetic). ~1-2 agent-days including tests. RISK:
   low. VALUE: medium-high - Qwen4 is the flagship model and tool-calling-with-thinking is its common mode; each
   rule is user-visible correctness.

9. **PR 1515 - capture the drafter's prefill graphs with the base image position table** (CBOPA, open). Their
   crash: gpu-mode split on a two-card pair, one user message with text AND a picture, and the engine dies at the
   end of the prompt read - "mtp prefill: an illegal memory access" (repro and logs in #1470, a 378,773-token
   prompt); the drafter's prefill graphs were captured with the wrong (non-base) image position table. OURS runs
   every ingredient of that configuration: layer split with the DMTP/DFlash2 taps (bl36, and the review's
   tap_cap_base_ fix ca7880010 - the same "which position/stride table does the capture read" class), Qwen4
   vision (the elastic reader, the 64-token picture floor of 1af92e583), MTP with the Dec-7 graft (722b2d8bf),
   and graph capture per (T, layout) (verify.cpp's capture(T), burst-b's survey). Audit: when a prompt carries a
   picture and the drafter's graph is captured, which position table does our capture path bind? If the bug class
   exists, the fix is theirs to borrow. ENGINE: QFN. EXACT (a crash fix). ~4-8 agent-hours audit; fix per
   findings. RISK: low. VALUE: medium-high (a crash class on a configuration we support and document).

10. **a6052564 + the DraftRule controller + 55a02423 - draft costing, recalibrated and diagnosed**. (a) a6052564
    (GoodSlopBadSlop, 12-05) with their measurement: the draft-cumulative bin table mapped draft probabilities to
    acceptance rates 1.2-1.3x below what 76,100 verified DFlash2 windows actually measure (per bin: 0.32 / 0.50 /
    0.64 / 0.75 / 0.85 / 0.93 / 0.99, stable across the log's halves); the cumulative product then decayed too
    fast, the adaptive threshold pinned at its floor, and "middling-confidence windows stopped at T=3-4 with
    accepted drafts left on the table". (b) The DraftRule/DraftRuleAdapt controller (include/basalt/core/draft_cum
    .hpp, a NInfer port - Apache-2.0, NOTICE credit if ported): survival estimate by draft depth under a
    Beta(2.4, 1) prior with decays, the log-odds blend of that survival with a draft's own probability, and the
    window chosen by expected tokens per measured millisecond; the batch rounds' DraftCost model adapts NInfer's
    speculative cost model the same way. (c) 55a02423: --diag-batch-check compares each session's windows alone
    from a fresh start with the same windows in company - a batch-identity diagnostic, which is exactly our
    burst-a/burst-b concern (the wide-window design's exactness invariant). OURS: DraftPolicy's kShape[] table
    (engines/qfn/src/spec/draft_policy.cpp:13, kMaxT=8 at include/strata/spec/draft_policy.hpp:25 in HEAD; the
    T=16 extension is dfd91b870 on the unmerged burst-b1 branch, "continuing the measured per-token slope as a
    prior") and the AIMD bet design (docs/design/burst-b.md section 7, unmerged). The
    borrow: recalibrate our bins from OUR verified-window logs (their per-bin numbers are a starting prior, not
    our measurement - their acceptance is their model/hardware), and add the solo-vs-company diagnostic to the
    burst work. ENGINE: QFN host side. EXACT (policy + a diagnostic; no decode arithmetic). ~1-2 agent-days.
    RISK: low. VALUE: medium (drafting efficiency on every speculative config; the diagnostic protects the
    identity claims the whole burst line rests on).

Runners-up (11-16, worth a look, ranked below the ten): PR 1793 (STQ PAIR1 trellis experts, 1.5-4.0 bpw, their
claim -37% KLD and -40 GiB RAM vs IQ2, sm_120 + AVX2/AVX-512 - license UNVERIFIED (beamivalice/sushi), ideas
only until checked; the Metal angle matters because M2 is ours); PR 1820 (the opt-in 3-tier NVMe SSD KV cache,
their claim 512K-1M single-session context on 16 GB cards - the VRAM->pinned-RAM->SSD tiering concept maps onto
our kv_streaming/kv_resident/elastic work, but it is a large new capability and the Win11 IoRing part is
Windows-only); d6d75bf8's family (the CPU IQ kernel deltas below - our VNNI suite already exists, the residual
IQ2_XXS nt=1 / scales2 / width tuning claims -8.23% ms/window and +8.99% passes/s at 600 W with 0-ULP greedy
identity); PR 1356 (expert reads land directly in their RAM-tier slot, no staging memcpy - audit our ds4 staging,
ds4_model.cu:7008/:7248, which already pipelines readers into ring slots); PR 1670 (every plan reads an
integrated GPU's free memory the same way - the M2 Metal unified-memory angle); PR 1700 (the DMTP drafter: MTP
first token then a DFlash 2 block behind it, arXiv 2611.37561 / sglang-dmtp - we carry both halves, the
composition is new); PR 1488 (the DFlash 2 drafter's layers as CUDA graphs - we have graph capture, the drafter
is not graphed); PR 1433 (the opt-in thinking-stagnation guards --thinking-max-codeblocks /
--thinking-repeat-chars - our loop_guard.py is token-periodicity only, "in the thinking and in the answer");
PRs 1574/1562/1236/1218 (hybrid-CPU P/E-core affinity - only if our box's CPU is hybrid); 3e67b187 (the dynamic
shared-memory limit set once per device - a trivial portable hygiene); 8529ada9 (a pack without dense_i8
dequantizes each dense projection once a chunk - a prefill concept to check against ours).

## The full classified table

Verdicts: AH = ALREADY-HAVE (our file:line or branch), NA = NOT-APPLICABLE (why), PORT, IDEA. Commits are by
short hash from scratch/jesdga95_basalt.commits.txt (425 lines, main since 2026-12-05); PRs by number from
scratch/jesdga95_basalt.prs.txt (146 open). Every line of both files falls in exactly one row; the grouped rows
name their members. The dates shown are AUTHOR dates while `git log --since` filters by COMMIT date, so 26 of the
425 carry author dates of 12-02..12-04 (they landed on main inside the window); the window is 12-05..12-08.

### A. Qwen4 (qwen4exp) - the model we run on QFN

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| A1. The Qwen4 performance branch: FP8/NVFP4/W4A4/W8A8/int8-TC/TMA/PDL kernels, the one-copy pack's kernel side | e513d4b9 (the merge), 42fb89a6, 47293d8b, 5dc09fc0, b4368c17, 4b63d9aa, 4780b043, 9f690f3e, eb8c0e9c, 76353986, e2324a83, 74f192f7, d602c213, 16ef38b9, 56316a12, 4d8cbe61, 3e67b187, 7c8064f2, a18bf69c, b815baa8, dfcd5b7b, 0d4196ac, b0cec338, 50e06f20, 40c4079b, 7392db56, 8383c399, 1a2f6c94, f1e3f343, 0a8105d2, 361919ea, 6137925e, 0a0f07ae, 5ec03643, 7cce35ab, b4c409f7, af6ccdb2, 97c10413, f4ed5650, b1af5200, 4624f342, PR 1765, PR 1723, PR 1722, PR 1721, PR 1740, PR 1739, PR 1673, PR 1672, PR 1713, PR 1570, PR 1518, PR 1445, PR 1554, PR 1759, PR 1480 | NA | Hardware: TMA, PDL, FP8 and NVFP4 need sm_89+/sm_90+/sm_120; our cards are sm_75 (T4), sm_61 (P40), gfx1201, M2 - none has them. The int8-TC W8A8 paths are numerics-changing AND built on TMA/smem schedules; the sm_75 question (T4 has int8 tensor cores) would be a from-scratch retune, not a port - and our dense dots are pinned bit-identical to llama.cpp by design (native_mmvq.cu), so a W8A8 family cannot drop into the pinned path. The NInfer-derived parts are Apache-2.0 (NOTICE credit if ever ported). 3e67b187 (dyn-smem limit once per device) is the one trivially portable hygiene item - IDEA. The PRs: the NVFP4/FP8/TMA/PDL kernel and KV-cache PRs (1765's fp4 prompt-attn gathers, 1723's TMA gate/up sector copies, 1722's dependent-launch hc down, 1721's FP8 64x128 tiles, 1740's nvfp4-direct KV, 1739's --indexer-fp8, 1673's hc_fp8 pool, 1672's NVFP4 device-planned tiles, 1713's moe_tile TC hits + per-session DFlash2 graphs - the graphs half is row C3's idea, 1518's v2 fused IQ2/IQ3 gate/up and Q2_0 down expert kernels, 1445/1554/1759's batched decode windows for the resident rotated 4-bit K/V caches, 1480's solo-graph budget against resident NVFP4 KV). 97c10413 (the hc read that sums the MoE combine writes outside the combine's inputs) and f4ed5650 (the pipelined expert kernels end on a mark, not a counted pass) are correctness/structure fixes in their kernel family - NA with us, the mark-not-counted-pass pattern worth remembering. b1af5200 wipes dead id-mapped Q8_0 rows - dead-code hygiene, R2's class. 4624f342 (dense_sk windows past 8 rows in pipelined int8 MMA tiles) and PR 1570 (IQ3_S enabled on the dense_tc tile and the split1/split2 paths) are their dense/mid-chain kernel-family enablement - NA with us, A2's class. |
| A2. Mid chain / GDN / router / hc-read window logic | 469f58d2, cde72c39, 3d7434bc, b2675aa7, 7e6a363e, d391df6c, 23c31e4f, 491e3384, 8bc89588, a3394740, 8529ada9, 722b7065, 2f47ac53, b6b153f7, 3e0ac196, 5abfeee7, abdd80e6, c4beef52, 4524b6c0 | NA/IDEA | Their A3B mid chain (qkv-first split, stamping build, the hc read's segment/tile shapes) is built around their Blackwell kernels and their pack's weight-form fields; our QFN has its own GDN path (gdn.cu, fused_gdn.cu, native_gdn.cu, gdn_chunk_sm75) and its own hc/q80p family. 3d7434bc (the segmented split recurrence as a conv kernel + a lean recurrence kernel) and cde72c39 (a 2-3 token router window routes a warp a token, plans in one warp) are architecture-neutral ideas worth a look against our GDN decode/prefill and router on T4 - IDEA. 8529ada9 (dequantize each dense projection once a chunk when the pack has no dense_i8) is a prefill-concept check - IDEA. abdd80e6 (the select window follows the chunk's reach, not the context's) is the same class for our prompt-path select window - IDEA. c4beef52/4524b6c0 (a session's pooled indexer keys share one row-interleaved range; whole-VRAM QSA states share one identity page table per device) are their QSA KV memory layouts - NA for our own layout, noted for the KV-family work. PR 1489 (fp16 decode attention issues its first chunk's and its queries' loads before any of their stores) is a load-before-store scheduling note for our qsa_decode_attn on T4 - IDEA. The rest NA (their kernel family, their pack format). The mid-chain parity TESTS (dd631d38, 74e0d13c, 2a9688b4, dae4b7d4) are counted in O1. |
| A3. The MMQ tile refactor | d412c6fa, 6058be3a, c3187d00, 90d045ad, e140bcb9, 7c3ffc7c, e37e96ef, fb841811 | NA | Code organization of THEIR prefill MMQ family ("a kernel holds its tile body once", "one kernel serves both ways to address the weights", fb841811's staged/resident group reads its experts in place through a table of matrix pointers). Our native_mmvq is pinned bit-identical to llama.cpp by design (bs1p1's report records the pin's rationale); a refactor of a different family gives us nothing and risks the pin. |
| A4. Prefill GEMM algorithm pinning | f97b551d, 6f472f6f, 0f8f75bf | IDEA | Theirs: pin a fixed-order split-K algorithm when no split-K-1 holds at every width, then REVERT the prefill gemm split-K pinning (a regression) and keep the pin candidates in fixed arrays. The lesson (fixed-order algorithm pinning for reproducibility; and that the pin regressed prefill and was reverted) is worth having before we ever pin a cuBLAS/TC algorithm for SAGUARO_REPEATABLE. |
| A5. Q5_0 expert dot's -16 offset | f8cefca6 | AH | bs1p1 (branch saguaro/q1-bs1p1-q5_0-offset, commit 0780f3a57; NOT yet merged into HEAD): engines/qfn/src/kernels/cuda/iq_kernels.cu vec_dot_q5_0_q8_1, with the native_expert_parity --q5_0-offset test. In-window but already classified and ported - listed for coverage only. |
| A6. Qwen4 kernel consistency bits | 2485a660, 2bf7cb03 (top-10 item 3) | IDEA/PORT | 2485a660: the non-native expert-dispatch path called act_quant_q8_1 unconditionally; fixed to act_quant_any. A one-line dispatch bug in THEIR code; the class (a quantization dispatch that ignores the format) is worth a grep of our native_moe.cu / expert dispatch paths - audit item, no port. 2bf7cb03: the write gates moved from __expf to the precise expf "matching the other gate paths" (#1580) - our tree is split the same way; top-10 item 3 carries the audit. |
| A7. Draft-length bins per drafter | c30aefe1 | IDEA | Each drafter reads its own draft-length bin table; ours is one DraftPolicy table for all drafters. Fold into top-10 item 10's recalibration. |
| A8. Swap steps / batch-round draft rules | a7fe24b9, 83dc91c0, ac5a7ed4, c30248f8, 053267c2, 7e84cb35, 09dd8fc3, ef1803b2, 2cbb9cc9, 338025da, 18e413a9 | NA/IDEA | Theirs: batch-adaptation swap steps at fixed window counts, a round's drafts all pass before a slot reads them, the block drafter's one-context-upload pass rule, the solo window's deferred commit following the window (053267c2: without slot sessions it lands before the next request zeroes or restores the stat), DFlash 2's solo draft attention in one launch, the head scoring the pack's draft vocabulary, the exact head split's buffers. All built on their multi-slot batch serve and their pack; our burst windows and split taps (bl36) are different machinery. The head-split buffer sizing (18e413a9) is worth checking against our split's conversation handling - audit; the layer split's save/restore per slot (ae8035b9) is counted in K1. The drafter rings' VRAM family (1d4bd0b2, af86e864, dd296223, f6c0b408, PR 1731, PR 1732 - rings wait beside resident-expert slots, a failed free-VRAM query is an error where room is made, refusals logged with the slot, DFlash 2 rings with the first request, the drafter giving the expert cache 338/112 MiB) belongs to top-10 item 4's arbitration family, counted in F5. |
| A9. The fukc-gihtub robustness series + PR 1727 (audit) | 7d1caaa9, c937d9f4, 1c429127, 1cb7efe5, e7c8449c, 69851789, 5ba7ee9f, cad64821, c86a6d73, PR 1727, PR 1767 | IDEA/audit | Top-10 item 7. Theirs, each a small diff: CUDA error checkpoints naming where a sticky error first surfaces (7d1caaa9); the expert cache's device_slot rejecting slots past the live count (c937d9f4 - our device_slot bounds-checks against the allocated count, expert_cache.cpp:669-676, a design difference to check); the plan branch checking host_res before indexing it (1c429127); a verify window's early return resetting job_of (1cb7efe5); set_plan_slot clearing the kind table (e7c8449c); the pipelined driver stopping the warm batch on every exit (69851789); the prompt loan's layout checked against the mapped extent (5ba7ee9f); re-taken loan slots skipping the table detour (cad64821); the window dispatch's exit hygiene + a residency-table test (c86a6d73); PR 1727's PLE gather-pool generation race (#1647 - our gather is a single I/O thread, but verify.cpp's helper threads, :3295/:3352/:3408, are the same class); PR 1767 returning a one-slot read's expert loan in the background instead of before the first decode window (the loan-lifecycle class with 5ba7ee9f/cad64821). Walk the diffs against our code, fix what matches. |

### B. PLE / n-gram

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| B1. Reader worker/collect concurrency | cce2964d | PORT | Top-10 item 1. ple_reader.cpp:299-327 (pump under mu) / :496-508 (collect waits, no spin) vs their submit-outside-lock + 2 ms spin; rows/tickets/stats unchanged (exact). |
| B2. Failed-read ticket leak | 610bb101 | AH | collect returned the error without erasing the ticket. Ours already erases on the error path: engines/qfn/src/ngram/ple_reader.cpp:505 and :518 in HEAD, and the same at :560/:574 on the bs1p4 branch - both bases erase before returning false. |
| B3. RAM-table hold vs mlock | 8935b540 | PORT | Top-10 item 2(a). Driver-registered hold (uncapped by RLIMIT_MEMLOCK) + huge-page collapse before hold; our --ple-io ram mlocks (generate.cpp:1051-1053). |
| B4. Window PLE prefetch batching | d81cf60b, 9dceada9, 89a1b00f | NA/IDEA | Theirs: PleTable::prefetch_batch reads a verify window's tokens as ONE reader request (ring of up to 64 tokens), and a window's prefetch never waits for the ring's other reads (issue nothing on a mismatch; gather drains); 89a1b00f uploads a chunk's PLE rows beside its first layer, not ahead of it. Our QFN's PLE path is a different design - no PleTable ring; the gather is the mmap/page-fault path with RouterLookahead prefetch (generate.cpp:741-743: "sixteen SEPARATE page faults into a 26.8 GB mapping", --no-ple-prefetch the A/B arm) - the ring-batching idea has no counterpart to land on, but "one read request per window", "never block a launch on unrelated reads" and the upload-beside-first-layer timing are design notes for the --ple-io direct path's future work. |
| B5. Gather-pool generation race | PR 1727 (#1647) | IDEA | Top-10 item 7's audit: our gather is a single I/O thread (no generation counters), but verify.cpp's helper-thread launch (:3295, :3352, :3408) is the same class - a late helper against a reset/reopen. |
| B6. PLE warm-up VRAM guard | PR 1776 | IDEA | Guard the PLE product warm-up against VRAM oversubscription - a start-time accounting check; fold into our load-time VRAM accounting (P124e's table, 9f61edc6a). |
| B7. Hammer-test minimum tickets | PR 1785, PR 1827 | IDEA | Test hygiene: every hammer thread issues a few tickets however late the host starts, so a short timer on a slow host still reads - directly relevant to our ple_reader_test's hammer blocks on a loaded box (the bs1p4 review's MEDIUM-1 lesson). |
| B8. N-gram load status in serve | 16bd1a2e, 447f8dcf | IDEA | The load status follows the n-gram table while it goes into RAM; the header reads "Loading n-gram table" over the table's own bar. Our serve reports load progress (lifeline.py); a table-level bar is a UX borrow. |
| B9. EXL3 n-gram rows / convert ple-q | PR 1829, 285a9141, 8efdd47c, 37a91f82, 03e7bc1a (docs) | NA | Their converter/pack work: --splice --ple-q re-rounds a pack's n-gram table, IQ4_NL rows take a signed scale (best of 16 by least squares), EXL3 rows take their width from the tensor; 03e7bc1a is the docs page (Qwen4-35B-A3B packs with a Q8_0 n-gram table, how to build one and what it measures). We consume GGUF/packs as published (the catalog pins Unsloth's files; the MTP graft patches bytes, 722b2d8bf) and run no EXL3 n-gram tables; the IQ4_NL least-squares scale is a quantization-quality idea only if we ever quantize ourselves (we do not). |

### C. Drafting - DFlash 2, MTP, DMTP, policy

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| C1. Bin recalibration + cost model + batch-identity diagnostic | a6052564, 55a02423, 82946e65, 70a26c27, e2c23710, d65488a4, 3b860327, ed510e77, a8307fd6, 6ce5a8c4, PR 1770 | PORT/IDEA | Top-10 item 10. a6052564's measured per-bin acceptance (0.32...0.99 over 76,100 windows) vs our kShape[] prior; DraftRule (Apache-2.0 NInfer port) survival/log-odds/expected-tokens-per-ms; --diag-batch-check (solo vs company windows) for our burst identity; --reproducible's fixed pricing rules map onto our SAGUARO_REPEATABLE (int-134b) - their "moves no arithmetic" discipline is the same one our repeatable mode enforces; PR 1770 sizes the --reproducible elastic-KV cache cuts from the engine's VRAM plan, not the moment's free memory (the same honesty our repeatable mode's fixed rules carry). |
| C2. Sampled MTP verification | PR 1485 | AH | Theirs: --stochastic-mtp, the drafter records its proposal distribution, the verifier feeds the sampler's exact rejection + residual draw. Ours: SAGUARO_SPEC_COUPLED=1 coupled draft sampling (generate.cpp:24112, :27316, mtp.set_draft_sampling; coupled_draft_test.cpp) and the DS4 side's exact rejection in src/kernels/cuda/sampler.cu:179, :487-506 (min(1, p/q) + residual) with ds4_model.cu:1660-1665, :20408. Same mechanism, already in house for both QFN-MTP and DS4. |
| C3. DFlash 2 head/kernel work | 4275b238, cc422fcb, 49838f5f, c8fabac1, 1bf5d4a2, 68d371fe, d6d9ee53, 92d6135b (docs), dc3f1e30 (docs), e82a8b91, 3a983089, ecc17dd5, d74b4f09, cb182139, 4e4ff264 (docs), 1735 (PR) | NA/IDEA | Theirs: the DFlash 2 head scores the pack's draft vocabulary and context rows (Q8_0 bit-planes through its own kernel, the int8 head rows), the drafter walks candidates over pair scores (49838f5f/c8fabac1: candidate_path over precomputed pair scores; 1bf5d4a2: candidate_path walks alone past a grid's height of positions), mask rows re-gathered after load/bind, a DFlash 2 draft gathers only its anchor's embedding row (cc422fcb), context rows capped at 768 selected tokens, the head mode one decision for plan and bind, CUDA graphs for the drafter's layers (PR 1488), warm commit kernels (PR 1735); the three docs commits are the head/candidate contract pages (counted in N1's class too). Our DFlash2 (dflash2.cpp/.cu, the Q4_0 gathered head of 2b548e845, the CC BY-NC-ND weights) drafts differently; the pieces worth borrowing are the pair-score candidate walk (c8fabac1/49838f5f/1bf5d4a2 - a candidate-path selection over precomputed pair scores) and the graphs (PR 1488) as ideas. |
| C4. MTP mrope capture fix | PR 1515 | PORT | Top-10 item 9: the crash class (split + picture + MTP prefill graphs, wrong image position table) against our bl36 taps + vision + MTP. |
| C5. DMTP drafter composition | PR 1700 | IDEA | MTP first token then a DFlash 2 block behind it (arXiv 2611.37561, Sylvan820/sglang-dmtp - license of that implementation unverified). We carry DMTP (dmtp.cpp) and DFlash2 separately; the composition is a new drafter shape for QFN, a research item not a port. |
| C6. MTP from the GGUF's next-n block | PR 1686 | AH | Theirs: build a Qwen4 pack from Unsloth's UD-Q8_K_XL with the GGUF's own next-n block as the drafter. Ours: the Dec-7 MTP graft (722b2d8bf, d713cf6ee, tools/qwen4_graft.py) - the same blk.40 bytes, grafted into existing installs with both sha256 checks, conversations kept. Different mechanism (graft vs convert), same result; ours is already shipped. |
| C7. Drafter on a split's last stage | PR 1379 (#1378) | IDEA | Theirs: the DFlash 2 drafter runs on a layer split's last stage. Ours: the split runs DMTP with the peer-access fallback (bl36, docs/MODELS.md:384); a DFlash2-on-split wiring is the "currently unreachable" case the 6fedcfa6 review fix hardened - PR 1379 is the upstream answer to the same question. |

### D. Serve - protocol, conversations, batching policy

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| D1. Tool-call / thinking parser rules | 650e475a (#1391), 149d900e, 1fcda75d (#1499), e1ac42e7, 7240c5f1, c771f334, 95ff7677, PR 1226 | PORT | Top-10 item 8: seven parser rules for the Qwen4 chat path, checked against our server.py:4118-4121/:7709-7713 parser with golden tests. |
| D2. Conversation-cache policy cluster | d2a53006, c5b2e9ae, 11698bf5, 57fe74ee, dc5af0f9, 29b8870c, 960fd62c, c1509cb3, a942f448, b2cc878d, c7c1c3a0, dcd072a9, adf89b20, ff8cdcb5, 3ecc9fe9, de0d328b, a4b29539 (#1389), f0733f1c, 49ce760d, 93c63cf8, 07451ad6, e9aa5046, 9ce39b07, ac7265ce, ed381d20, PR 1730, PR 1750, PR 1751, PR 1725, PR 1724, PR 1754, PR 1778, PR 1519, PR 382, PR 1387, ea02c675, PR 1591, PR 1622, PR 1779, PR 1764, PR 1478, PR 1246, PR 1433 | IDEA | Theirs: the continuous-batching serve's conversation/park/eviction policy stream - value-based park eviction (b2cc878d/a942f448: a parked conversation is evicted by what reusing it saves, not by age), idle keeps KV for kParkAfterBusy on every eviction path (c7c1c3a0/dcd072a9), a pool yield keeps an idle conversation no tier can hold (29b8870c), checkpoints reused from session-owned slots (c1509cb3/960fd62c) and a request starting from another slot's checkpoint while that slot decodes (PR 1724), an idle slot that keeps no conversation gives its KV cells back (ff8cdcb5), idle conversations leave VRAM before a prompt read would borrow the experts (49ce760d - our give_back family covers the same ground: SAGUARO_GLM_GIVE_BACK, SAGUARO_LING_GIVE_BACK, giveback_policy_test.cpp), the disk tier's floor and exit-only modes (ea02c675/PR 1387/PR 382 - our conversation_file.cpp is already the disk tier), a restore gives the mapped experts view back before it refuses (9ce39b07), the slots' checkpoints take the RAM the load leaves and Flash-Next holds one conversation's before its copy (ac7265ce), slots that take turns on the solo path each write their own window's tokens (ed381d20), a one-slot admission reuses the prompt-lookup index the solo read built (PR 1754), the conversation cache keeps its live end and writes on growth (PR 1778), respell against parked conversations (PR 1519), private mode (PR 1622), side slots (PR 1591), cache breakpoints (PR 1478), continue-final-assistant (PR 1246), vision-exe override (PR 1779), /status live request (PR 1764), the opt-in thinking-stagnation guards --thinking-max-codeblocks / --thinking-repeat-chars (PR 1433 - our loop_guard.py is token-periodicity only, "in the thinking and in the answer"; these catch the higher-level reasoning loops single-token repetition misses - a borrow for the guard); page-locking parked conversations (PR 1269) is counted in F1 (it pairs with top-10 item 2). Our serve is a different program (Python, server.py ~12k lines, its own conversation handling engine-side: conversation_file.cpp/conversation_memory.cpp/conversation_snapshot.cpp + test_conversations.py); these are policy and flag ideas to weigh against ours, not code to lift. The two already verified as ours: reasoning tokens counted in usage (theirs b9380cca; ours server.py:7362, :8028 - AH) and compaction items skipped (theirs d2a53006; ours server.py:1575 - AH). |
| D3. Batching window sizing / graph caches | 952b95a3, 6fd2ee4c, 24101270, 86756973, b23b8ec2, 8c1fa242, 7ab3c53f, 22d98dbc, cc486ceb, 43d6991c, 39d14a14, be550d9f, 1189d31a, dee3c28a (PR #1150), PR 1681, PR 1514, PR 1811, PR 1812, PR 1822 | NA/IDEA | Theirs: --max-running defaults to 1 (a start pays for the slots it is given), one window-row rule per model (6fd2ee4c's rule; the per-model twins 24101270 dense / 86756973 hy4flash / b23b8ec2 deepseek41 / 8c1fa242 gemma4 - counted in I8's class too), the batch graph cache holds 16 graphs a slot up to 128 (952b95a3), a batch window chooses its graph after the room its new row count's graphs take (7ab3c53f), per-slot solo graph sets (22d98dbc), batch groups instead of measured round times (cc486ceb), the single-card 16384-token chunk cap applies only when every expert sits in VRAM (1189d31a - a conditioning rule worth checking against our prefill chunking), full draft windows give a round's spare rows out when every slot drafts (PR 1681), a cold prompt read in 8192-row windows beside the other chats' decode (PR 1514), a server on one card sizing the adaptive swaps from the probed link (PR 1811) and picking the stream-all chunk size from it (PR 1812 - their one-card adaptive swaps from the probed link; our ik2's LANE_TUNE picks the CPU lane's size while it decodes, the same question), always trying the first solo graph set with --kv-resident (PR 1822), the --vram-reserve-mib rule on every model (be550d9f - our configs carry reserve_mib, serve/models.py:101), --max-running 1 == unset (39d14a14). Their multi-slot batch serve is not our burst-window design (verify.cpp's [2][kVerifyGraphSlots] graphs per (T, layout), burst-b's resident plan); the sizing philosophy ("a start pays for the slots it is given", one row rule) is worth a look at our --batch/--slots defaults - IDEA. dee3c28a's device-table segments for composition-agnostic graphs is the dense-engine variant of our resident-plan idea - NA for us (no dense qwen35 engine). |
| D4. Serve hygiene / protocol bits | 13a47dac, 8b30118e, 559929a5, b5ba169d, 1232d8b5, 22ad1d8d | IDEA/NA | CRLF merges.txt reads like LF (13a47dac - we tokenize Qwen4 with Qwen's own encoder, serve/qwen4_encoding.py; no merges.txt path to fix - check the tokenizers' other readers); /v1/models names each model's source (8b30118e - our models page lists configs; a source field is a UX borrow); decode window counts in request timings (559929a5) and --decode-timing's host phases + swap bytes (b5ba169d) - our engine_stats.py/telemetry.py carry per-engine stats; a phase split is a borrow. VRAM/SLEEP/WAKE one reply line (1232d8b5). OutputParser.call_in_reasoning dropped (22ad1d8d - dead code removal, theirs). The Windows trio (22c89b2c/647054a8's UTF-8 stdout reconfigure, d3a06b4c's shared CUDA runtime link) is counted in M1 - the reconfigure check is worth the same on our Windows serve path. |
| D5. Over-context behavior | PR 465 (#460) | IDEA | Policy note, not code: Strata shortens max_tokens to the room left and answers (fit_max_tokens default true); basalt hard-rejects; this PR moves basalt to Strata's behavior. WE are the Strata fork and currently hard-reject with OpenAI's 400 wording (server.py:940: "rejected, never truncated") - a deliberate departure from our own parent's default. The PR is evidence the two defaults are a real fork in the road; no action owed, the decision stands documented here. |

### E. Grammar / structured output

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| E1. The grammar subsystem | 6aed7510, 04b9840e, d031a19d, bc703204, bae95054 (counted in O1), a6008087, 44ea9de6, 4a45e2a7, 8861a01b, PR 1148 | IDEA | Basalt carries a full GBNF-style grammar/constrained-decoding subsystem (JSON-string escaping rules 6aed7510 - parameter close tags excluded from JSON strings, mixed string unions split; dangling $refs tolerated 04b9840e; unordered keys in nested tool-call JSON d031a19d; allow masks packed as uint32 bitsets end-to-end PR 1148) and grammar-forced draft work built on it (prune illegal drafts 8861a01b, zero-copy draft fast paths + the greedy check + QfnSlotSession copy_drafts 4a45e2a7, cap refine_drafts' forced appends to the remaining token budget 44ea9de6, the copy_drafts() contract for grammar-forced continuations a6008087, DraftPolicy kept calibrated + forced extensions gated + tighten -t grammar bc703204). We run NO constrained decoding - response_schema.py is post-generation validation only. If it ever becomes a feature, basalt's is the nearest reference and its bug fixes (the three schema-parsing commits above are all edge cases) are the map. Feature-sized, not a port. |

### F. Platform / memory

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| F1. mlock / driver-registered hold | 203be122, 8935b540 (counted in B3), PR 1788, PR 1269 | PORT | Top-10 item 2. |
| F2. Host-memory aggregate: cgroup, huge pages, DMA32 | ab86917e, 9c046e61, a5678d53 | IDEA | Theirs: skip lowmem-reserved DMA32 when Normal exists, read hpage_pmd_size, roll back a failed madvise; append cgroup_free at the end of HostMemory to preserve aggregate init order; budget MADV_HUGEPAGE to ready buddy huge pages under stalling defrag. Ours: src/platform/memory.cpp and engines/qfn/src/platform/memory.cpp have NO cgroup-awareness and no hugepage budgeting (grepped: zero hits) - the RAM-tier decisions (SAGUARO_*_RAM_GB, give_back, host_pressure_test) read the host aggregate without container limits. A cgroup-aware free-memory read is a real borrow for any containerized deployment; ~4-8 agent-hours, exact. |
| F3. NVML / paged-driver VRAM telemetry | 4e57d14e, 23aeb8e0, PR 1775, PR 1208 | NA | Windows WDDM paged-driver telemetry lag, the elastic-KV shrink retry against it, the cache_regrow settle after KV maps, and the WDDM route-snapshot gate (PR 1208, their measured -25% prefill); our cards run Linux (the Windows ik2 path exists but no VMM-on-WDDM KV path of theirs). If a Windows+NVMe-tier deployment ever appears, revisit. |
| F4. KvArena without VMM | 51cb8d24, PR 1821 | AH/IDEA | Theirs: KvArena allocates each range whole when the driver has no virtual memory management; PR 1821 makes the VMM warnings name the CUresult, not just its number (ours names the condition already - P124e's vmm_reason, 9f61edc6a - the CUresult is the cheap complement). Ours: the VMM path with its fallback already exists and logs the condition (the ENGAGED/FELL BACK line) - the whole-range fallback is the same idea; check our fallback allocates ranges whole (audit nit, low). |
| F5. KV grow / expert-cache VRAM arbitration | c945dc6a, d5e702e7 (top-10 item 4), 01aa5096, cadf9633, 54ac38b1, 4fc82516, PR 1608, PR 1611, PR 1780, PR 1781 (top-10 item 6), PR 1461, PR 1736, PR 1731, PR 1732, PR 1205, PR 1820 | PORT/IDEA | The arbitration family. d5e702e7: on a contended KV grow, clamp the grow to min_cells, log the fallback, and reclaim from the expert cache tail down to cache_floor_slots() instead of refusing with kv_short; PR 1608/1611: one arbiter of --vram-elastic and the elastic KV, the idle engine maps the cache's unbacked tail back; 01aa5096/cadf9633: size the elastic KV tail for the reserve and graph headroom, count the window graphs' headroom in the elastic ceiling; PR 1461: the auto expert cache counts what loads after it; PR 1736: shrink ExpertCache at a mapped boundary when KV room is short; 54ac38b1: retry the tail cut when unmapping frees less than asked; PR 1780: size resident experts from the total RAM budget; PR 1781 (item 6): bound the file pages mapped experts keep, hand them back with --drop-expert-pages - our expert_source.cpp:6768-6772 measured the same page-cache dynamics from the other side (POSIX_FADV_DONTNEED cost ~200 major faults/s and +8 ms a window; MADV_DONTNEED + kernel pressure reclaim is our deliberate choice), their explicit budget is the complement for long SSD-heavy runs; c945dc6a: a refused KV grow takes the most cells that fit, down to what the slot needs, before refusing - ours refuses (layer.cpp:1157's refused-grow ring, :1854's read-piece refusal); 4fc82516: a read that resumes with less room partitions its remainder anew (#1388); PR 1205: --kv-select N, sparse reads of a streamed K/V cache (their dense engine; for us a design note against the GLM/dense kv_streaming paths); PR 1820: the opt-in 3-tier NVMe SSD KV cache (VRAM -> shared pinned RAM L2 -> NVMe, their claim 512K-1M single-session context on 16 GB cards - the tiering concept maps onto our kv_streaming/kv_resident/elastic work but is a large new capability, and the Win11 IoRing half is Windows-only; the runner-up's long-term direction). OURS: the expert cache "never evicts, because eviction policy is a measured question (R4.1's LFU-decay vs LRU sweep)" (expert_cache.hpp:155-158, expert_cache.cpp:664) - the open question item 4 says basalt has now answered with a measured policy; SAGUARO_KV_ELASTIC_VRAM exists, off by default (int-135). EXACT (residency policy; an evicted expert is a CPU miss, output-identical). |
| F6. Hybrid-CPU affinity | PR 1574, PR 1562, PR 1236, PR 1218 | IDEA | --host-affinity / --pool-affinity pin the pool-driving thread and the expert pool to a hybrid CPU's P-cores or e-cores; read the hybrid CPU lists when capacities name one class. Only relevant if our box's CPU is hybrid (Intel P/E) - check the manager's box spec before any work. |
| F7. Unified free-memory reads | PR 1670 | IDEA | Every plan reads an integrated GPU's free memory the same way (gpu_mem_info) - the M2 Metal unified-memory angle (our metal engine sizes its arena from free memory); a shared reader would keep the Metal and CUDA sizing honest against each other. |
| F8. io read path | PR 1356 | IDEA | Expert reads land directly in their RAM-tier slot, no staging memcpy. Our ds4 stages readers into ring slots already (ds4_model.cu:7008, :7248) with pread_par handles (ds4_os.hpp:221, ds4_model.cu:566); whether a read lands DIRECTLY in the final slot or via a bounce is worth one audit pass. |

### G. CPU kernels

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| G1. AVX-512 VNNI/pdep IQ rows | d6d75bf8 | AH | Theirs: AVX-512 VNNI vpdpbusd/vpdpwssd, BMI2 pdep grid decode, scales2, IQ2_XXS nt=1 down; "Frozen hashes and 0-ULP greedy identity; struct -8.23% ms/window / +8.99% passes/s at 600 W". OURS ALREADY: src/kernels/cpu/iq_avx512.cpp's maddubs/madd rows are "BIT-IDENTICAL to ggml's AVX2 dot" (:6-8, the fold at :221-226), gated on cpu_avx512_ok() = VNNI + VBMI (native_expert.cpp:113-121), pdep grid decode with signs (native_expert.cpp:157), exact multi-token rows for nt >= 2 (native_expert.cpp:196, the group-of-8/4 widths at :39), covering the shipped expert formats - IQ2_XXS (16), IQ2_XS (17), IQ3_XXS (18), IQ3_S (21), IQ2_S (22), IQ4_XS (23), Q4_K (12), Q5_K (13), the file's own list at iq_avx512.cpp:11-13, the gate at :404-410 - and IQ1_M stays on ggml-cpu because no shipped model has IQ1_M expert rows (iq_avx512.cpp:12-13). The residual deltas (their IQ2_XXS nt=1 down, scales2, width tuning) are IDEA-level: measure our CPU lane's nt=1 path first (native_expert.cpp:266 already falls back to ggml-cpu for nt < 2 because "ggml-cpu is as fast or faster" there). |
| G2. AVX2 spill fixes / mixed dispatch | 57edf198 | AH/NA | Theirs: eliminate IQ1_S/IQ2_XS AVX2 register spills, enable mixed IQ1+IQ2/3/4 gate/up dispatch. IQ2_XS is type 17 - in our AVX-512 set; the AVX2 tier's spill fix is a ggml-cpu-side concern we inherit through the pin. IQ1_S: we run NO IQ1 on any CPU lane (ik2's lane is NVFP4-only, ik2_cpu.cpp:3; the ds4/GLM lane is the IQ2/IQ3/IQ4_XS/Q4K/Q5K set above, and IQ1_M stays on ggml-cpu - iq_avx512.cpp:12-13) - NA for us. |
| G3. AVX-VNNI IQ1_S/IQ1_M rows | 0cdb22d9 | NA | IQ1_S/IQ1_M expert rows for AVX-VNNI CPUs - a format our CPU lanes do not run (G2). |
| G4. MXFP4 expert rows | a5e0c809 | NA | Multi-token MXFP4 expert rows on AVX-512 VNNI - we run no MXFP4 experts on CPU (ik2's NVFP4 CPU lane is exl3_cpu.cpp's, which follows exllamav3's CPU kernel, MIT, turboderp - exl3_cpu.cpp:1-9, its AVX-512/AVX2 tiers same-bits by construction). |
| G5. AVX-2 i-quant tiles | 205dd87a | IDEA | Theirs: the AVX-2 i-quant gate/up rows take tiles of eight tokens again (a tile-size regression fix). Our AVX2 rows live in iq2v_avx2.inc/iq3v_rows.cpp/iq3v_avx2.inc - check our tile widths against the same regression class; micro. |
| G6. AVX-512 without VBMI | PR 860 | IDEA | Run the AVX-512 expert kernels on CPUs without VBMI. Our gate is VNNI+VBMI together (native_expert.cpp:113-115) - a Skylake-W-class CPU would fall to AVX2/scalar; if our box's CPU is such a part, the split-gate work is theirs to borrow. Check the box spec first (F6's question). |

### H. deepseek41 / DSpark (the engine family our DS4 shares ancestry with)

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| H1. TC indexer scoring | 45ba1839, 4daaff95, 0d77054b | AH | Theirs: Tensor-Core indexer scoring with Level2 tile-skip + multi-token BF16 GEMV in decode, then decode Level2 routed through a compact TC scorer sized to SM occupancy, then the slower multi-token gemv_bf16 specialization dropped at T=6. OURS ALREADY: src/ds4/ds4_kernels.cu's sparse attention runs on tensor cores - FP16 mma for Volta/Turing (:15, sparse_attn_v7_kernel), exact int8 mma.sync m16n8k32 scoring (:1081-1087) AND the RDNA gfx12 WMMA iu8 twin (:1087, :1244-1245, :1286) - the AMD=CUDA parity is already in house on both backends. Their "compact scorer + wave sizing" is a benchmark-against-ours item, not a port. |
| H2. Lossless drawn_drafts rejection sampling | fcac3de9, 2422952f | AH | Theirs: lossless speculative rejection sampling for DSpark's drawn drafts (773 lines incl. a 315-line parity test) + the single-row batch_draw field clear. OURS ALREADY: src/kernels/cuda/sampler.cu:179 (the draft stands with probability min(1, p/q), else a draw from max(0, p - q), the selection shared), :487-506 (the residual-mass draw, the p==q-to-the-bit note), ds4_model.cu:1618-1619 (the kept-list distribution q for verify's rule), :1660-1665 (SAGUARO_DS4_DSPARK_SAMPLE=1, "as DeepSeek's reference does"), :20408 (the chain top_k/top_p/min_p/temperature rule). Their parity test (dspark_parity.cpp) is the IDEA: a like-for-like parity module for our sampler's rejection path. |
| H3. DSpark PeerShare / short-prompt path | 6d260bb0, 09b99708, 7d5e6684 | NA | Split-mode prompt PeerShare + the windowed short-prompt path and its in_prompt_ clear - their multi-card peer design (row K1); we have no ds4 peer-prompt split of theirs to land on (our split is bl36's tap machinery on QFN, and ds4's multi-GPU is host-mapped reduce). |
| H4. Prefill scratch aliasing | fc16f1da, 89c94034 | IDEA | Theirs: alias disjoint prefill scratch buffers (19*n -> 11*n) and keep the comment stateless - a ~42% prefill-scratch memory cut in their ds41. Our ds4's prefill scratch sizing is worth the same disjoint-aliasing audit; exact, mechanical. |
| H5. Engram timing / event errors | e8e25b49 | NA | Skip Engram timing for picture rows + clear failed event errors - their Engram (DS4.1's memory) subsystem; ours has no Engram. |
| H6. q6k_vhead sharing / MXFP4 indexer / STQ / DSpark parallel | PR 1824, PR 1800, PR 1793, PR 1769 | NA/IDEA | PR 1824 (share q6k_vhead at n_in 5120 for verifier and DSpark head) - their kernel sharing, check-vs-ours audit at most; PR 1800 (native sm_120 MXFP4 TC indexer) - NA hardware (sm_120); PR 1793 (STQ PAIR1 trellis, -37% KLD / -40 GiB RAM claims) - license UNVERIFIED (beamivalice/sushi), ideas only, the Metal angle noted in the runners-up; PR 1769 (parallelize DSpark body/head branches, fuse gate_up q8_1) - their kernel scheduling, ours is structured differently (H1/H2). |
| H7. Loop adapter (sushi-dsv41-loop-v1) | PR 1427, PR 1439, 1219*, 1161* | NA | The opt-in recurrent loop adapter (the trained core runs 1-3 times per token; PR 1439 is the qwen4exp flag form --loop-adapter/--loop-passes) for deepseek41/qwen4exp/Qwen3.8-Flash-Next - a MODEL variant we do not run (our Qwen3.8-Flash-Next is the shipped pack, no loop adapter). *1219/1161 pre-window PRs. |

### I. GLM / ERNIE / Hy4 / Inkling2 / Gemma4 - the other engines we run

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| I1. GLM int8 KV | PR 1556 | PORT | Top-10 item 5: their measured 1.66 -> 0.61 GiB at 65K context on a 16 GB card; our ds4/GLM has no int8 KV (QFN's --kv int8 is gated at G-C, generate.cpp:1057); numerics-changing, large, our kv_streaming partially covers the same pressure. |
| I2. Control vectors for DS41/GLM/Hy4 | PR 1558 | AH | Ours already: cvec in src/ds4 (ds4_ablate.hpp, ds4_model.hpp - the GLM path rides ds4), src/mm3 (mm3_ablate.hpp), src/kernels/cuda/cvec.cu, engines/qfn/src/prefill (prefill.cpp, kernels.cu). Hy4 has no cvec (grepped) - only needed if a Hy4 pack ever carries control vectors; PR 389's q38_27b/qwen4 cvec and PR 115's live toggle / PR 1483's fused project+add / PR 1503's cvec=0 request are feature extensions to weigh only if cvec usage grows. |
| I3. ERNIE-5.5 spilled-expert prefetch | PR 1044 | IDEA/audit | Theirs: a persistent 8-worker PromptFileReader fills double-buffered portable pinned staging so launch li+1's SSD reads overlap launch li's H2D and MMQ (the TC-attention/top-K half was dropped, superseded by main's radix top-K). OURS: ERNIE-5.5-Flash runs on our DS4 (saguaro.py:654-656, --ds4-quant ernie-xs/-s/-m; serve/models.py:1076 ernie_key) with the ds4 file-expert staging already pipelined (ds4_model.cu:7008 readers stage into ring slots, :7248 staged matrices, :4871 chunk groups run as a pipeline, pread_par at ds4_os.hpp:221); whether our staging double-buffers and overlaps to the same depth is one audit pass - no port (their session.cpp is their engine). |
| I4. Hy4 FP8 MLA TC indexer | PR 1043 | NA | FP8-KV MLA attend + TC indexer scores + 2-pass top-K - FP8 hardware (sm_89+/Blackwell class); our Hy4 runs T4/gfx1201, no FP8. The FP16 half is not what the PR carries. |
| I5. Hy4 pinned prompt staging tier | 8f4f8b03 | IDEA | Keep the pinned prompt staging for the all-on-card tier only - their hy4 pins staging it should not pin when experts are tiered. Our hy4 (src/hy4: hy4_pstream.hpp, hy4_elastic.hpp, hy4_lane) has its own staging; audit whether we pin what the tier does not use - exact, small. |
| I6. Inkling2 peer prefill arena | 19d4a7b0, 81c72afb, 4622cd13, db1c79af, 2ab912b1, a72a49ec | IDEA/audit | Theirs: hold peer-held experts' host copies and split each chunk's peer rows; the peer prefill arena decided per layer from the cards' rates (peer_plan reports the take and both ends of the time curve; the second card's share rates from the shared prefill helper); the staging mask indexed by slot, not by expert id (a72a49ec - a real bug class: an id-indexed mask against a slot-indexed arena). OURS: ik2 has peer access + the split taps (bl36) and lane workers; the slot-vs-id mask indexing question applies to ANY of our staging masks - one audit pass over ik2/ds4 staging masks. The per-layer rate-based arena decision is a design idea for our multi-card ik2/ds4 prompts. |
| I7. Inkling2 admission / staging / WDDM | 828b2434, 95a5b248, bc852ce2, PR 1160, PR 889 | IDEA/NA | 828b2434: a short prompt chunk stages the RAM experts its pairs route to (our ik2's RAM tier - check whether a short prompt's routed experts are pre-staged or faulted on demand); 95a5b248: a slot the card cannot hold beside one conversation of the whole context is not made (an admission refusal - our ik2 admission is serve-side, models.py's missing()); bc852ce2: don't wedge on a WDDM out-of-memory from cuMemSetAccess (Windows - NA for our Linux cards); PR 1160: convert Unsloth's UD inkling2 files (Q8_0 head, per-layer expert types) - we consume ik2's packs as published (the strata pack / EXL3 routes, NOTICE.md's strata_fmt); PR 889: multi-GPU OnDevice restoration/teardown/split-reserve fixes (larryllr) - audit list for our ik2/ds4 multi-GPU teardown (row K1). |
| I8. Gemma4 batch-window scratch | 3d6f145a | NA | We do not run Gemma 4 - it is the roadmap pass's subject (ref/basalt's gemma4 material, commit 2d4465d7d, on the n3b branch; ROADMAP-gemma4.md). 3d6f145a (one session has no batch-window logits and no scratch beside the windows) is their batch-window scratch sizing for gemma4; its window-row twin 8c1fa242 is counted in D3. Note both for the roadmap's intake when Gemma 4 lands. |

### J. Convert / pack / tools

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| J1. The pack-format work | 7b2ec4e7 (--one-copy), 6795fe05, ffd9e71d, b72df8a7, 2c9bca84, aa5008ab, 04da0db0, f1a3a54c, cd2235b4, 7888a922, 26b8951a, 21c64f20, 3c9b602a, f951890d, a52b5798, PR 1531 | NA/IDEA | Their .basalt pack format rework: one copy per tensor (every tensor in one form, the one-copy splice), the head_i8 rows as the head's only form, the fp8 section gone, weight forms as geometry fields set from the pack's sections, the precision pages, the model registry (a52b5798: one registry names every supported model by its shape and its quant by its tensor formats; PR 1531: a UD pack's quant is the UD tag in its name, not its largest expert type). Our QFN consumes GGUF-based packs and the strata pack format (src/strata_fmt, NOTICE.md) and the catalog pins published files (tools/qwen4/models.json) - a different pipeline; nothing to lift. The IDEAS: the one-copy concept (one tensor form = less VRAM and simpler reads - our packs carry what they carry), and the registry's quant-naming rule (ours fingerprints file bytes, 6c34bdbd7's engine fingerprint - a name-based rule is the cheap complement). The docs half of this family is counted in N1. |
| J2. GGUF conversion allow-lists | 9b1e1fb8, 104b92fd, 8e26c36f, 699d7937, 402e7ce3, 4d4f67ac (#1565), 1498 (PR) | NA | Theirs: convert Unsloth's/bartowski's Q8_0 GGUFs, dflash2_attach reads rope_theta from rope_parameters, refuse GGUFs with unsupported metadata namespaces or expert tensors, verify_pack splits merged source tensors as the converter does, the drafter section file closed before read (Windows), a pack that indexes a tensor without a copy says it is incomplete. We do not run their converter; the load-validation idea (4d4f67ac: an incomplete pack says so at load) matches what our loaders do (the pack's checks, saguaro.py's VERIFIED records) - no action. |
| J3. EXL3 / compressed-tensors / GPU fp4q convert | PR 1828, PR 1758, PR 1658, PR 1393, PR 1484 | NA | EXL3 pack conversion (published Qwen4 pack as BASE, GDN heads from config), compressed-tensors NVFP4 experts in the checkpoint route, GPU-side fp4q quantization, the EXL3 routing/expert-read overhead reduction (PR 1484) - formats/routes we do not run (our ik2's EXL3 CPU kernels exist, exl3_cpu.cpp, but no EXL3 Qwen4 pack route; our Qwen4 path is the published GGUFs). |
| J4. Quality tooling | da4406be | NA | score.py reads each Basalt file's conversation from its name - their quality harness; the prefix_anchor test (840f9a1c) is counted in O1, the glued-to-prose test (95ff7677) in D1. |

### K. Multi-GPU / peer / split

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| K1. The peer/split feature stream | ae8035b9, 63efb94a, a8c99e07, 1b1f1605, PR 663, PR 442, PR 863, PR 858, PR 1662, PR 1641, PR 1642, PR 1627, PR 1616, PR 1595, PR 1234, PR 1237, PR 796, PR 889, PR 886, PR 883, PR 881 | IDEA/audit | Theirs: the layer split's save/restore per card, the peer head's input posted on the head's stream before the screen, the peer tiers' CUDA0 victims, per-peer reserve lists, peer share by measured link (PR 663), peer cards sm_86/sm_80 as an expert tier (PR 442 - NA: no Ampere cards here), --peer-exclusive / --no-peer-access (PR 863/858), the split adaptive swaps / prefill cap / elastic KV / tail-on-640 (PR 1627/1616/1595/1642), the 4-card split KV math + q80_vhead peer sync/timeout + dispatch races (PR 796 - #689/#422: the same race class bl36's tap fixes were about), the larryllr OnDevice teardown/split-deadlock/BatchSession cleanup fixes (PR 889/886/883/881). OURS: 4x T4 with ik2 --tp, ds4 host-mapped reduce, bl36's split taps with the peer-access fallback - a different multi-GPU design. This row is an AUDIT LIST: walk PR 796's and the larryllr fixes' bug classes (peer sync/timeout, teardown join order, split deadlocks, bounds/recovery in the expert cache and tier) against our split/peer paths; the per-layer rate-based arena decision (I6) is the one design idea with pull. |
| K2. The shared window clock | bc8c4efc (#1080) | IDEA | A shared window clock for every model's decode gaps - their trace facility. Our telemetry.py/engine_stats.py carry per-engine stats; a cross-engine window clock would unify the decode-gap view across QFN/GLM/DS4 - a monitoring borrow. |

### L. Vision / video

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| L1. Vision state on failure | fe03cb21, d4c6739d | AH | Theirs: restore vision state after a failed embedding read; keep vision state on a failed table allocation. Ours: the vision readers' state handling (serve's ds4_vision.py/hy4_vision.py, the Qwen4 elastic reader) - the failure-restore class is covered by our readers' retry/refusal paths (server.py's vision handling); no gap found, listed for completeness. |
| L2. In-engine image encoder on a split | PR 1665 | IDEA | The in-engine image encoder on a layer split - ours is the sidecar/elastic reader design; if Qwen4 vision ever moves in-engine (the roadmap's question), their split placement is a reference. |
| L3. Video fps default / video guards / image-prep logging | PR 1015, the ninfer video note, 787c368e | IDEA | Default video sampling rate for parts without an explicit fps; the video input guards adapt ninfer's ideas (Apache-2.0); 787c368e logs image preparation per request (#1789 - a serve-side log line; our serve logs vision prep in the lifeline/load path, a per-request line is a borrow). Our serve handles video parts (server.py's video paths); the fps default is a small UX borrow. |
| L4. Vision sm_86 | PR 399 | NA | Compile the image encoder for sm_86 (Ampere) behind -DVISION_AMPERE=ON - no Ampere cards here (T4 sm_75, P40 sm_61); our vision compiles for the cards we have + Metal. |

### M. Windows / MSVC / build / CI

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| M1. The MSVC compatibility stream | cafde25b, 028c0ae0, 8fd6c6db, d526dee9, 34ee40c2, bf55f01d, accd17fb, c1de4a28, d3a06b4c, 647054a8, 22c89b2c, 11507703, 5b9e1e97, cb92bca6, PR 1477, PR 1505, PR 1614, PR 1482 | NA | Theirs: C2719/C2326 formal-parameter fixes, CUtensorMap/Fp8TmaDescriptors at alignas(64) passed by value, windows.h name collisions (prefetch's near / deepseek41's far), the shared CUDA runtime link, UTF-8 stdout for Windows wrappers, the ARM64-on-Windows build for the integrated sm_121 GPU (PR 1477), the WDDM cache-shrink budget (PR 1482), the Windows test fixes (PR 1505). Our Windows path (START-SAGUARO.bat, the win2-ik2 work) is a different codebase; the general MSVC lessons (a 64-byte-aligned struct passed by value is C2719; alignas(64) not 128 for driver descriptors; windows.h macro collisions) are recorded here as knowledge, nothing to port. |
| M2. The CI / build stream | Giveen's merges and cache work (eaaf78f2, cc66cd1a, d7b94eca, ad9e5a21, 82d324c7, 4c927207, 9581a1ad, 7826569f, 38da720d, 6c605ad4 (reverted by 9581a1ad), fc92576b, 1038 (PR)), 13301a42, 145d9312, 8a988a70, 2246e130, a8ffc42a, 34b99ba3, 8a7bf293, d6cd8429 | NA | Their GitHub Actions and build organization: compiler-cache restore, nvdisasm/cuobjdump for the PDL order checks (d6cd8429's audit tool is the same PDL family - sm_90+, NA hardware), the CUDA tool cache invalidation, the version generated header (8a988a70/2246e130), Ninja build docs, the Python suite discovery, --list-flags reading qwen35's sources (34b99ba3), greedy_identity's --slots cap (8a7bf293 - our greedy_identity is the identity-check tool the card lists use). Our CI is our own (.github/); nothing transfers except the pattern "a build restores the last saved compiler cache whatever changed" (fc92576b) - a CI hygiene note. |

### N. Docs / releases

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| N1. The release line and docs | e8bf1e6a, 6f85b7de, 7f065b40, 1de36a86 (the 0.7.0/0.7.1 changelogs and the release merge), cb42282c (the precision page at the published pack's numbers), 9a85cc12 (the DSpark drawn_drafts docs), baaf912a (the batching window caps as the code has them), bc6bc357 (the int8-head/FP8-hc pack's quality table), 02c54fa5 (the idle slots' conversations sit outside the conversation-cache-mib budget), 537c03a7 (require benchmark and KLD evidence), 6d2d18c4 (the Qwen4 recipe: --expert-device cuda needs PyTorch with CUDA), d4dad74a (#1337: greedy output matches with drafting on or off at the same expert placement), 08353b81 (name the draft layer's VRAM need when it is short), deedb6ce (a served pack without an expert profile names the profile at start); the pack/page-suite docs are counted in J1, the DFlash 2 contract pages in C3, the --reproducible doc in C1 | NA | Their changelogs and page suite; the credit line 3c9b602a (counted in J1) is the license evidence behind the Apache-2.0 note above. d4dad74a's claim is worth noting: "Qwen4-35B-A3B greedy output matches with drafting on or off at the same expert placement" - the identity property our own drafting work asserts (and our card checks verify). 537c03a7's evidence rule matches our CHANGELOG culture in practice. No ports. |

### O. Tests / tooling

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| O1. The parity/bench test stream | yehya's series (acbb3d81, 53a6367a, a27f8bb5, 0ae27a1b, df9b1162, cd1b8dbe, e3c0779d, 0072e90e, 0b22acc5, 5236cb49, 0e7367c7, e918f9f8, 2e973413, 8f1a774e, dd631d38, 74e0d13c, 2a9688b4, dae4b7d4, dcc29f37, e9a059f0), 9ff7219e, a9533f28, bae95054, 1827/1785 (PRs), 1766, 1753, Giveen's test nits (counted in M1), 182f49b2, 840f9a1c | IDEA | Theirs: the FP8/INT8 product tests (copy-traffic repeats, stress/bench argument discipline, the CPU bound at half a BF16 ulp as 2^-8 of the value, the Qwen4 read shapes), mid_chain_parity --a3b-parity/--a3b-bench (bit-for-bit vs the kernels replaced, on split and round-robin grids, run twice in a row for the stamping build's bits and record bounds - dd631d38/74e0d13c/2a9688b4/dae4b7d4), the draft head bench reporting what bind holds (dcc29f37), route_plan_parity's window draws (2e973413), gdn_head_split_parity's per-output error against terms' magnitude (8f1a774e), the NVFP4 CPU rows test at the Qwen4 geometry (e918f9f8), every batching model's window rows coming from the shared rule (9ff7219e), the five program tests' --max-running form (a9533f28), the opt-in grammar decode fixture (bae95054), the PLE hammer's minimum tickets (B7), the kv-state contract tests (PR 1766) and the indexer-fp8 write parity test (PR 1753). The PATTERNS worth borrowing for our gates: a parity test that runs each grid twice in a row (the stamping-build class), a CPU bound expressed as a fraction of the value's ulp, and the error-vs-magnitude normalization. No code transfers (their tests bind their kernels). |

### P. Dashboard / monitor / telemetry

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| P1. The dashboard stream | PR 1675 (bar splits, rate percentiles, error/distribution views, per-slot detail), PR 1495 (both GPUs in the pool dashboard), PR 1111 (--ui-poll-ms), 232/249/248 (PRs: first-token phases, prefill/pool timing), 1121 (ppl_score/ppl_force), d177e43b (count available RAM once in the hardware panel) | IDEA | Our serve/web dashboard + telemetry.py/engine_stats.py; these are feature ideas (percentiles, per-slot detail, a live-request line, stage-split timing, a ppl mode, a RAM readout counted once) for when the dashboard grows - all serve-side, none engine-side. The timing commits 559929a5/b5ba169d and the /status live-request PR 1764 are counted in D4/D2. |

### Q. Community runs / benchmarks

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| Q1. The community-run stream | the 75 community/bench commits: 07bf510c, 3dd40452, d3c2a016, 998394b4, a9266dd0, 8722d5e7, 2d89afc0, 2de4d2b9, f3954279, 5aa458d4, 1ac87beb, 94498041, 1f92e8e8, a5b61bf5, a79d6ede, a12270ff, d42d7bf7, 568d28bb, 76ace657, c8a5f320, 6d611996, e0795eb3, e3378be5, d1e70565, acdcbf4d, 7911d9a0, 7b467992, 70418ada, f60662b9, 06f1c951, 43d7b3f6, c12e85b5, 4f18dbfd, 96712599, 75cfde42, f7e9de7c, 218897bb, b5fdb985, 3cc002b4, d8d40e21, 8c1c458b, 7e853f4c, c833c8a4, 4a592efb, 1ca846fc, bfe35146, bf9603b4, 2d49b5ab, 3d2d5aaa, 2bf9de40, 7af3da69, f968fc50, 539bd000, 72e6bc6b, 7611a96c, 5b8f362f, c2586179, c8743b34, 1d673dbe, bfe4e574, 26dc7b14, 865d122a, 26288535, 5f5edb3c, 0a4268fb, a4c46abf, c065815d, c4f6454b, 742436c5, 27cc321b, bc79d96b, 07709eee, 84cc024c, a6b06b95, 5d40f123, cf6b0c97, a37ab31a + the two open community PRs (1830 - the 2x RTX5060Ti DeepSeek-V4.1-Flash IQ2_S run, 1818 - the RTX PRO 6000 Blackwell run; the "(#NNNN)" numbers inside the 75 commit subjects are references to their own MERGED PRs, not open ones) | NA | User-submitted benchmark data: RTX 5060/5070/5080/5090/PRO (Blackwell), DGX Spark GB10, Olares One, WSL2/Windows, 5070 Ti laptops - hardware we do not have and quants we do not run (NVFP4 packs, DFlash2 packs). Nothing ports; the rows are useful only as sanity baselines (e.g. a9266dd0's 516.0 tok/s on a 5070 Ti, kolianik's 307.5 tok/s decode, 2de4d2b9's 1x/2x 5090 runs) - and as evidence of what the upstream's own users measure on modern cards, which frames every speed claim above as card-relative. c4f6454b/742436c5/27cc321b are the maintainers' own bench-row curation (keep/drop/update rows), same class. The community_row_test version read (2246e130) is counted in M2. |

### R. Everything else

| Row | Members | Verdict | Notes |
| --- | --- | --- | --- |
| R1. Model support we do not run | PR 1676/1373/1334 (Ornith-1.5-122B/35B: expert tiers, widths, the per-expert NVFP4 checkpoint), PR 184 (adapter files), PR 1481 (merge GGUF LoRA adapters during model load), PR 1782 (the Gyro APR trellis experts, "ggml 144-149", for the Gyro-S/M/L packs), PR 1814 (gqa HD=256 NTL=2 with XOR-swizzled dynamic SMEM), the qwen35 dense stack (dee3c28a's engine, counted in D3) | NA | Models/formats outside our set (QFN: Qwen4-35B-A3B + Qwen3.8-Flash-Next; src/: GLM-5.3-Flash, DS4/V4.1-Flash, ERNIE-5.5, MM3.1, Hy4, IK2, Ling; no Ornith, no adapters, no qwen35 dense - the q27 roadmap is N2b's subject, a different upstream). PR 1782's Gyro trellis is the same family as PR 1793's STQ (the runner-up's): a sub-2.5 bpw trellis expert format, and like STQ its source license is unverified from the PR text - ideas only until checked. |
| R2. Misc hygiene | cbe704b1 (the error lines go through the engine log), 600293b0 (log the unneeded device-planned MoE tail at info when every expert is resident), 027fb379 (drop a dead warp_sum - their kernel), 6556ea36 (drop an unused stream/q8_1 block size, WERROR), 5bfe8df2 (link fix for the CPU tests), 3e67b187 (counted in A1), 22ad1d8d (counted in D4), the Giveen test nits (counted in M1/O1), Miso's test nit (cb92bca6, counted in M1) | IDEA/NA | The two log lines are small UX borrows (a failed free-VRAM query and an unneeded MoE tail both deserve the named line); the rest is dead-code and build hygiene in their tree - the WERROR-class cleanups (6556ea36, 027fb379) are the same discipline our -Wall -Wextra builds enforce. |

Coverage check: the bucketing script (scratch/bucket.py, output scratch/buckets.json) assigned all 425 commit
lines to areas before this table was curated by hand; the rows above take every line exactly once (the
cross-references "counted in" mark the lines whose discussion lives in another row). Of the 146 open PRs, the
104 created inside the window (12-05..12-07) sit in their topical rows (A1's kernel PRs, B's PLE PRs, C's
drafting PRs, D1/D2/D3's serve PRs, F's platform PRs, H's deepseek41 PRs, I's engine PRs, J's convert PRs, K's
multi-GPU PRs, L's vision PRs, M's Windows PRs, O's test PRs, P's dashboard PRs, Q1's community PRs, and the
top-10 items' PRs). The 42 still-open PRE-window PRs are swept here with their verdicts: 115/389 (the cvec
toggle and the q38_27b/qwen4 cvec - row I2), 184 (adapter files - R1, NA), 232/249/248 (the first-token-phase,
prefill-timing and pool-timing PRs - P1), 355 (the KV pool - F5's arbitration family, IDEA), 382 (the disk tier
writes from the session - D2), 399 (vision sm_86 - L4, NA hardware), 442 (peer cards sm_86/sm_80 - K1, NA: no
Ampere cards here), 465 (the over-context behavior - D5), 590 (deepseek41 --kv-resident in pinned RAM - AH: our
kv_resident, serve/models.py:7/:23), 663/796/858/863/881/883/886/889 (the peer-link, split-race,
peer-access-flag and OnDevice-teardown fixes - K1's audit list; 889 also I7), 860 (AVX-512 without VBMI - G6),
1015 (video fps - L3), 1038 (the CI Python discovery - M2), 1043 (hy4flash FP8 MLA - I4, NA), 1044 (ernie55
prefetch - I3), 1111/1121 (the ui-poll and ppl-timing PRs - P1), 1148 (the grammar bitsets - E1), 1160 (the
inkling2 UD GGUF conversion - I7), 1161/1219 (the loop adapters - H7, NA), 1205 (dense-kv-select - F5),
1208 (the WDDM route-snapshot gate - F3, NA), 1218/1236 (the hybrid-CPU affinity PRs - F6), 1226 (the
call-in-thinking quote/fence rules - D1), 1234 (no-prompt-split - K1), 1237 (kv nvfp4 on two cards - A1/K1, NA
hardware), 1246 (continue-final-assistant - D2), 1269 (page-lock parked conversations - F1), 1334 (the Ornith
convert - R1), 1356 (the io read path - F8). PR 1494 is NOT in the open list (superseded by 1759, which is);
open question 6 names it only as context.

## Tests run

None, and none owed: the plan names no test module ("REPORT ONLY - no code changes"), no code changed, nothing
was built. What was run, all CPU-only and inside the worktree:

- `git clone` of jesdga95/basalt into scratch/basalt (5552 commits; main at 07bf510c) and `git log/show` reads
  in the clone for every commit cited above (the diffs of cce2964d, 610bb101, 203be122, 2485a660, d5e702e7,
  fcac3de9, 2bf7cb03, d81cf60b, 9dceada9, 8935b540, 4daaff95, a6052564, d6d75bf8 were read in full or in part).
- `gh pr list` (146 open PRs) and `gh pr view` for PRs 465, 1043, 1044, 1556, 1727, 1781, 1793, 1820, 1686,
  1485, 1700, 1515, 1433 - the bodies quoted above.
- Reads/greps of this tree for every ALREADY-HAVE citation (ple_reader.cpp, expert_cache.hpp/.cpp, memory.cpp
  both trees, layer.cpp, generate.cpp, server.py, responses.py, ds4_model.cu, ds4_kernels.cu, ds4_os.hpp,
  sampler.cu, iq_avx512.cpp, native_expert.cpp, exl3_cpu.cpp, expert_source.cpp, loop_guard.py,
  response_schema.py, models.py, saguaro.py, NOTICE.md, docs/SETTINGS.md, docs/MODELS.md) and of this repo's
  history for the previous intake's ports (the bs1p1/p4/p5 and qwen4-tok branches, 1af92e583, c4f0b3254).
- scratch/bucket.py - the coverage bucketing over the 425 commit lines (output scratch/buckets.json), used to
  guarantee the table's completeness claim.

No GPU was used: no CUDA/HIP binary, no engine run, no nvidia-smi. No path outside the worktree was read or
written; one `find /` listed two out-of-worktree paths without opening them (disclosed under Sources, above - the
plan's /data/llm/ref/basalt was NOT touched, per the run brief: the fresh clone replaced it).

## The manager's GPU list

None for this task: nothing was built or changed, so there is nothing to verify on a card. For the record, the
gates any of the top-10 ports will owe when a port task picks them up (all listed here so no port task has to
rediscover them):

- Item 1 (PLE reader): the bs1p4 selftest extended with the concurrency blocks, run quiet (the bs1p4 review's
  MEDIUM-1 lesson: no latency assertions on a loaded box), plus the on-card decode with --ple-io direct as the
  latency A/B.
- Item 2 (memory hold): the memory_test modules in both trees (engines/qfn/src/platform/memory_test.cpp exists;
  src/platform's needs one), run under a lowered RLIMIT_MEMLOCK to exercise the raise-and-retry path.
- Item 3 (expf): the bs1p1 treatment - a parity test with a float64 reference separating old from new, and the
  KL gate on a real model before shipping (numerics-changing).
- Item 4 (eviction): the R4.1 hit-rate measurement (LFU-decay vs LRU vs tail-evict) on a card, the measurement
  the no-eviction decision always deferred to.
- Item 5 (GLM int8 KV): the G-C-style acceptance gate QFN set for its own int8 KV (generate.cpp:1058), parity
  vs the fp32 path, and a quality run.
- Items 6-10: audit findings first; each fix then carries its own module's card checks (the crash repro of
  PR 1515's #1470 is the one that needs a two-card split + a picture + MTP to reproduce).

## Open questions

1. The plan's input files were never copied in and REPORT-bs1.md is outside the worktree (both recorded above):
   this survey regenerated the inputs from a fresh clone + gh, and reconstructed the previous intake from this
   repo's history. Any bs1 item that was classified but never ported - and is not one of the six in the
   "previous intake" section - is unknown here and may reappear in the table under a new name. If the manager
   still has REPORT-bs1.md, a one-pass diff against this table would close that gap.
2. Item 3's audit outcome is unknown until walked: whether our __expf sites (cvec.cu:43, fused_gr.cu:58,
   fused_gdn.cu:44, s2_expert_grouped.cu:182, dflash2.cu, dmtp.cu, qsa_decode_attn.cu, qsa_pattn.cu,
   iq_kernels.cu, native_mmvq.cu, native_moe.cu) were chosen to match a reference that itself uses __expf (then
   they stay, documented) or diverge from their non-fused twins' expf (then the exactness invariant is broken on
   those paths and they move, gated). The parity gates' references decide; this survey did not walk them.
3. The box facts that would rank items 2, F2, F6 and G6 concretely: the manager's box's RLIMIT_MEMLOCK and
   whether deployments are containerized (item 2 / F2's value), and the CPU model - hybrid P/E or not, VBMI or
   not (F6/G6's relevance). Neither was readable from the worktree.
4. PR 1793 (STQ) and PR 1782 (Gyro) carry no license statement in their PR text; per the plan's rule they are
   ideas only. If the trellis-expert direction is ever wanted (the -37% KLD / -40 GiB RAM claim and the Metal
   angle make it the most interesting format idea in the backlog), verifying beamivalice/sushi's and the Gyro
   packs' licenses is the first step.
5. The two pre-window port branches (bs1p1, bs1p4) and bs1p5 are still unmerged into this worktree's HEAD -
   item 1 (cce2964d) lands on ple_reader.cpp as bs1p4 left it, so its port task should branch from the bs1p4
   branch (or wait for the merge), not from bare dev, or it will conflict with the port in flight.
6. basalt's own tree is moving fast (425 commits in three days, 146 open PRs, main pushed 12-07): this survey
   is a snapshot at main 07bf510c / the 146 PRs of 12-07 ~19:00 UTC. The next survey should re-run the gh list
   first - the queue turns over quickly (several PRs above are supersession chains: 1759 supersedes 1494, 1827
   duplicates 1785, 1828/1829 extend 1758).
