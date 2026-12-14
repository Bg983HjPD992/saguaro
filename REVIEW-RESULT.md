# REVIEW-RESULT - plan-kv-prefix-share

VERDICT: **MERGE**

Reviewed `git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` (one commit, `79b3c4167e`:
REPORT-plan-kv-prefix-share.md added, 627 lines, nothing else) read-only against
PLAN-plan-kv-prefix-share.md and REPORT-plan-kv-prefix-share.md. The plan is DESIGN ONLY, NO CODE
("Base: saguaro/q1-int-1310a. DESIGN PLAN ONLY, NO CODE ... Commit only the REPORT"), and the diff
is exactly that: one committed design report, no code, no build file, no generated file
(serve/qfn_engine.py and engines/qfn/serve/server.py untouched - the generator rule is not owed),
no test touched. PLAN-*.md and scratch/ left uncommitted per the plan's "Commit only the REPORT"
(PLAN-*.md is gitignored, REPORT-up-sweep-1213b.md likewise; verified via `git check-ignore`).

## Correctness of the deliverable (the plan's required content)

Every element the plan names is present and checked:

- **Scope discipline**: only the FIRST item of the excerpt (basalt #2511 + #2553) is covered; the
  report says so explicitly (REPORT:7-8) and the lines after the excerpt are treated as context
  only, as the plan requires.
- **The cited REPORT copied into the worktree**: `scratch/REPORT-up-sweep-1213b.md` recovered from
  git history commit `71f05ad696` - verified byte-identical to the committed blob
  (`git show 71f05ad696:REPORT-up-sweep-1213b.md` vs the scratch file, `cmp` IDENTICAL), and its
  lines 358-365 match the plan's quote verbatim. The original out-of-tree path
  (`/data/llm/saguaro-q1-up-sweep-1213b/`) was NOT read - disclosed at REPORT:12-17, and this
  review did not read it either.
- **Upstream PR code read**: `scratch/kv-prefix/pr2511.diff` (23 files, +1020/-97 - counted from
  the diff itself, matches REPORT:23-24 exactly), `pr2553.diff` (108 files, +5338/-279 - counted,
  matches REPORT:26-27), both bodies present; the candidate revisions recorded in the bodies
  (`d263d1fc9` at pr2511-body.md:46, `3972ec3ec` at pr2553-body.md:47) match the report's claims.
- **Our matching code read, every file:line verified**: this review re-opened ~45 of the report's
  citations at this HEAD - all accurate: vmm.hpp:49-94/:35-38 (VmmRange, the one-line discipline),
  vmm.cpp:91-138 (per-device check + vmm_reason), :217-227 and :398-410 (RW-only set_access on
  both backends - the report's "no read-only mapping exists yet" holds), :259-439 (HIP ROCm 6+),
  :412-427 (the RX 9070 XT translation-flush quirk), :443-457 (the no-VMM stub); layer.hpp:216-269
  (QsaState) with slot_elastic at :249-251; session.hpp:64-68 (slot_cells/resting), :123-136 (the
  fit/rest/need/backed API and the "no window in flight" settle contract), :198-204 (the host_epoch
  precedent); kv_stream.hpp:1-27/:5 (host-authoritative streaming, the 4,224 B int8 page figure),
  :65-76 (KvStreamMap); kv_prefix_keep.hpp:34 (SAGUARO_KV_PREFIX_KEEP default off - confirmed);
  generate.cpp:747 (--kv fp16 default), :931 (--serve one-token-per-batch-window), :1009/:1045
  (prompt-cache defaults), :1857 (batch_serve), :10567-10709 (the give/take path), :16697-16699
  (the ~40-90 ms 4-card-split admission figure), :16700-16735 (SAGUARO_SLOT_COPY_DIRECT +
  direct_slot_copy + conversation_checkpoint_copy at :16727), :16736-16779 (eslot bookkeeping,
  slot_mem_note, qsa_slot_budget at :16772), :16780-16792 (slot takeover), :18052 (slot_admit_fit),
  :18219-18234/:18261 (the copy directions), :20324-20335 (AdmReq ids), :20406-20408 (the BQ
  answer), :20414-20458 (adm_decide's own/main prefix match), :14175-14180/:27258-27280/:27272
  (SAGUARO_CACHE_ROOT_RUN read/retention/root_at), :27402 (cuts); conversation_cache.hpp:27-61/:33-36
  (pin=N)/:72 (~118 MB)/:281-294 (conversation_prefix); conv_cache.hpp:1-30 (the one-branch limit)
  and :272-288 (the LCP stderr lines - confirmed, token_lcp at :277); root_boundary.hpp:57-69
  (leading_run_end); conversation_snapshot.hpp:20-22/:48-52/:152-157 (save with unchanged_tokens/
  reused_bytes, copy, wake, restore_prefix+borrows); session_dir.cpp:1-6; verify.cpp:4738-4874
  (stage_batch), :4772 (host_epoch_stale), :4774-4791 (capture_batch/capture_commit_batch at :4786);
  batch_rows.hpp:30-40 (first_row_past_backed); batch_read.hpp:126-130 (slot_admit_direct);
  geometry.hpp:26-27 (n_layers default 48, qsa_interval 4), :86-106 (qwen4_35b_a3b sets
  **n_layers = 40 at :89** - the report's "40 layers" is the model geometry, correct), :80
  (n_qsa_layers); serve/qfn_engine.py:311-317 (ADMIT_SHORT_FIRST), :351-360 (the VRAM/RAM error
  classes), :713-746 (the stall watchdog), :1056-1094/:1293-1302 (the batch protocol);
  docs/SETTINGS.md:149/:2362/:2364/:2370/:2372; docs/DIVERGENCE.md:531-537 ("upstream serves one
  conversation; we run 1-2 chats at a time on 4 T4s", 2 chats +40%); docs/BENCHMARKS.md:40 (the
  P40 community run with SAGUARO_GLM_ELASTIC_KV_GB); .gitignore:22 (scratch/); VERSION
  1.3.10-beta.1; generate.cpp 30,952 lines and qfn_engine.py 4,659 lines (both counted).
- **The byte arithmetic in §5 checks out**: 4,224 B / 4 cells = 1,056 B/cell/layer (consistent with
  layer.hpp:219-220's int8 layout + "one FP16 scale per 64": 2 KV heads x 256 dim x 1 B x 2 (K,V)
  = 1,024 code bytes + 32 B of scales); 10 QSA layers x 1,056 B = 10,560 B/token ~= 10.3 KiB;
  8K/16K/30K prefixes -> ~83/165/310 MiB per conversation (recomputed); fp16 2x. #2511's 178 MiB/
  slot at 16K is the same shape.
- **All seven required report sections present**: what upstream does (§1), what we already have
  with file:line (§2), the design with files/switches/how it fits the one shared decode step (§3),
  risks (§4), expected gain per card - T4 x4 / P40 / RX 9070 XT / Metal at 1-2 chats with agent
  workloads (§5), cost in hours (§6), the card test that would prove it (§7).

## The brief's checklist

- **Correctness bugs**: none - there is no code. The design is internally consistent: the
  same-virtual-offset share keeps captured graph pointers valid (§3.1.3), the settle discipline
  rides the contract session.hpp:124-131 already carries, and the O(1) needs_privatize fast path
  is the shape #2511 measures.
- **Feature-OFF unchanged**: vacuously true (no code), and the design commits both axes to
  default-off switches with a byte-identity OFF arm (REPORT §4 risk 8) - the house gate.
- **Locks/threads/stdout interleaving**: no code surface. The design's one thread-interaction risk
  (a coalescing follower vs the stall watchdog) is named and given a fix shape (REPORT:474-479,
  risk 10).
- **Generated file**: serve/qfn_engine.py and engines/qfn/serve/server.py are not in the diff.
- **Tests**: the plan names no test module (a design task - there is no code to test), so none
  were run; this review ran none either. The report's §7 lists the off-card and card tests owed at
  implementation time, and §7.6 honestly says the design plan names none itself.
- **Paths outside the repo / secrets**: none accessed. The out-of-tree path appears only as
  provenance with the non-read disclosure (REPORT:12-17); the grep for key/secret/token patterns
  over the committed report is clean.
- **Commit hygiene**: one commit, single file, author Ken Sanislo <ken@intherack.com>, no
  Co-Authored-By / Claude-Session / Assisted-by trailers (counted: 0), working tree clean.

## Findings

### MEDIUM

None.

### NITS

1. **REPORT-plan-kv-prefix-share.md:610-612** - the §9 record says the commit was made "by
   named-path force-add past the shared info/exclude, which names it at its line 1271, verified
   via `git check-ignore`". At review time `git check-ignore -v REPORT-plan-kv-prefix-share.md`
   returns rc=1 (NOT ignored), while PLAN-plan-kv-prefix-share.md and REPORT-up-sweep-1213b.md ARE
   ignored - so the exclude either changed since the coder's run or the claim was wrong. Harmless
   (the committed content is exactly right and force-add is a no-op on a non-ignored path), but the
   process description does not hold as of this review.

### INFO

1. **REPORT:23, :26** - the upstream head SHAs (`007d95dd4c`, `7e41124cb1`) are not independently
   verifiable from the local artifacts; the recorded candidate revisions match the fetched bodies
   (pr2511-body.md:46, pr2553-body.md:47) and both diff stats match the report exactly, so the
   fetch record is coherent. gh-api state is as of the fetch date, as disclosed.
2. **The card list stands as written** (REPORT §7): mangonel's axis-A ABBA with the
   rewind/reset/give-back corners under SAGUARO_DEBUG_SLOT_GUARD + SAGUARO_DEBUG_VA, paul's
   one-line vmm_reason() gate first, mortar's HIP read-only-flag smoke then A/B, mac's off-reason
   line, the axis-B cold-burst A/B with the watchdog-interaction check. No GPU work was run or is
   run by this review; the list is the manager's.
3. This review added nothing to the commit beyond REVIEW-RESULT.md itself; no GPU touched; no
   sub-agents; relative paths only; no cd, no git stash, no git add -A.