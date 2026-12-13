# REPORT-shortlist-138.md - one ranked 1.3.8 shortlist from tonight's five survey reports

Run of 2026-12-13 on branch `saguaro/q1-shortlist-138` at `cde67168cb` (the local `saguaro/q1-rel-137`
the plan names as base; 1.3.7-rc1 + slot-picture-saves). Code-free, host mangonel: no code changed,
nothing built, no GPU touched, no sub-agents, no questions asked. Survey inputs read via `git show`
(copies under gitignored `scratch/inputs/`, not committed). Every top-10 item's load-bearing
file:line was re-grepped at this tree (the verification table is at the end of §1).

## 0. Inputs, review verdicts, dedup

**Inputs read** (all via `git show`, none committed): `saguaro/q1-up-strata-1213:REPORT-up-strata-1213.md`,
`saguaro/q1-up-maya-poly-1213:REPORT-up-maya-poly-1213.md`, `saguaro/q1-up-basalt-1213:REPORT-up-basalt-1213.md`,
`saguaro/q1-ideas-ledger-1213:REPORT-ideas-ledger-1213.md`, and the built-work reports
`REPORT-int-138a.md` (+ its `SWITCH-TABLE.md`), `REPORT-gfx12-q8-onecopy.md`,
`REPORT-ckpt-reuse-workload.md`, `REPORT-gfx12-ckpt-capture.md` (§5), plus the `REVIEW-RESULT.md`
on all eight branches.

**Review verdicts: all eight are MERGE-WITH-NITS - nothing was rejected, so nothing is dropped.**
The reviews' corrections are folded into this shortlist: the #9485 fixer's list is the review's 17
sites, not the report's 11 (item 6 below); #2203's cap already exists for the M3.1 picture path
(`serve/mm3_vision.py:29/:44/:58`) and is missing only on the Qwen4 path (§3); the ckpt-reuse bench's
two log figures need the capture confirmed before reading (§2, MEDIUM-1); the ledger's drifted
pointers (dflash2.cpp:532, dflash2.cu:894-896, qfn_engine.py:2930+, CMakeLists.txt:1355-1357,
CHANGELOG.md:305) are noted where they matter.

**Duplicates merged** (same change seen twice = one item): one-copy Q8 gfx12 (ledger §0.5/§2.5 =
branch `q1-gfx12-q8-onecopy`); batch-mtp-passes (ledger §2.1 = Basalt #2022 = int-138a merge 1);
loop-guard-hesitation (ledger §2.2 = PolyStrata #674 = int-138a merge 2); mtp runkeys (ledger §2.3 =
Strata #9404 = int-138a merge 3); `SAGUARO_CKPT_LIVE_REUSE` (ledger §2.7 = branch
`q1-ckpt-reuse-workload`); verify-row top-k copy-back (maya-poly §2.6 = ledger §2.12, Maya #1671);
#9434's Q8_V70 half (strata §3.10) vs its Q8G half the ledger already classified ALREADY-HAVE
(`SAGUARO_SM75_Q8G` default-on, `native_mmvq.cu:2980-2988`) - one item, audit-gated (§3). The strata
release HIP kv-grow race (5173db0965) and the ledger's B3 remap crash (34b21d389) are ADJACENT but
different fixes - kept as two lines (§3).

**Base note:** the plan names `saguaro/q1-rel-137`; the local ref is this worktree's base
(`cde67168cb`, 1.3.7-rc1 + slot-picture-saves). The remote ref of the same name has since advanced
to `fcea245180` (**Saguaro 1.3.7-rc7**, 35 commits ahead: rc2's three merges, rc3/rc4's Metal fixes,
rc5's Pascal dp4a table fix, rc6, and rc7 = the gfx12-ckpt-capture pullback - the four batch-stack
rows out of the gfx12 defaults, already merged). Every citation here was verified at `cde67168cb`;
the surveys agree the rc2-rc7 delta touches none of the cited regions except known line shifts
(`generate.cpp` +55/+141 in rc4: 9607->9662, 19994->20135, 5805->5806; `mtp.cpp`'s Metal capture
guards), so every finding holds on the rc line too - and the ckpt-capture report's own check stands:
nothing in its racing path differs between the two trees. The gfx12-ckpt-capture report names rc5 as
its plan's base; same disclosure, same conclusion.

**Framing:** the surveys flag six items FOR-1.3.7-FINAL (crash / wrong-output / hang). 1.3.7 is at
rc, so the shortlist - the 1.3.8 queue - carries them with their class marked; a manager can cherry-pick
any of them into a 1.3.7-final instead. Ranking is expected gain on our hosts (T4 x4 mangonel, RX 9070 XT
mortar, P40 paul, Mac) x confidence / agent-hours, weighted to Ken's goal order: throughput for 1-2 chats
+ agent workloads (long contexts, resumes), then TTFT under load.

## 1. The top 10 for 1.3.8

Each: what / source / exact / hosts / cost / the 4-line brief ready to queue.

### 1. The watch-stream commit-event fix (the 1.3.7 BLOCKER's structural fix, owed for 1.3.8)

- **What**: record the verifier's deferred-commit event on a per-verifier "watch" stream no capture ever
  claims: in `commit_deferred` record an intermediate event on `cs_` (safe - commit_deferred runs on the
  serve thread, outside every begin/end capture), have `watch_` wait it (cudaStreamWaitEvent), record the
  dcommit event on `watch_`. Every `cudaEventSynchronize` of a dcommit event then waits an event whose
  recording stream never captures - legal under every reading of HIP's rule. ~25 lines in verify.cpp +
  two members in verify.hpp. Closes the race that exited mortar's engine (two in-flight requests lost;
  one hit in ~5 h of agent traffic); the shipped pullback (four batch rows out of the gfx12 defaults)
  only lowers the odds.
- **Source**: designed in `REPORT-gfx12-ckpt-capture.md` §5 (branch `saguaro/q1-gfx12-ckpt-capture`).
  Its minimal-safe pullback (four batch rows out of the gfx12 defaults) is ALREADY MERGED on the
  remote's 1.3.7-rc7 line (`fcea245180`; the branch's step-3 commits 2fc840c7ca/72e616149c are its
  content) - what is owed for 1.3.8 is the structural fix, which the pullback does not provide: the
  race is structural and the lock-free event wait runs on every admission whatever the defaults.
  Racing sites verified at this tree: verify.cpp:5053/:5120, generate.cpp:2497/:20148-20157/:22148.
- **Exact**: yes by construction (stream ordering; same completion, no byte moves) - but the new
  completion ordering owes the card gate (greedy tokens equal on/off + the long state-check run,
  b2a2c3360c's 132-mount shape).
- **Hosts**: every host (the lock-free event wait runs on every admission); the crash was observed on
  the RX 9070 XT, CUDA's exposure is the open half (does CUDA reject the wait too).
- **Cost**: S code + M card gate. Risk: low (a stream-ordering change on the commit path).
- **Brief**:
  1. On a branch off int-138a's line, add `watch_` (lazily created non-blocking side stream) + one
     intermediate event to `Verifier`; rewire `commit_deferred`'s event record per §5 of
     REPORT-gfx12-ckpt-capture.md (~25 lines, verify.cpp:5053-5124 + verify.hpp members).
  2. CPU: `arch_defaults_test`-style direct build of any touched host TU; `tools/check_non_linux.py`;
     the off-card suites the repo names (no engine run off-card).
  3. Card gate (manager, mortar): greedy tokens equal watch-on/off; the §8 repro's state check
     (SAGUARO_KV_VERIFY) over a long run; the 132-mount validation shape.
  4. Report exactness + the crash-signature absence; the manager decides whether 1.3.8 ships with the
     four batch rows still opt-in (they stay opt-in either way until priced - §2 arm B4).

### 2. #9539 zero-copy combine (Strata) - the top speed item

- **What**: read the pinned `m_ymiss_` rows inside the combine kernel instead of
  `copy_rows_from_mapped_after` -> `parts_out` -> `native_moe_combine_multi_hits_*` (~40 launches per
  window + the VRAM round-trips removed). Port the `STRATA_ZERO_COPY_COMBINE` half only; the
  `STRATA_ADAPT_FETCH_DMA` half is N/A (no ADAPT_FETCH in our tree).
- **Source**: Strata PR #9539 (open; not in v0.2.29/v0.2.30). Our shape verified: verify.cpp:2646
  (copy) -> :2667/:2672 (combine).
- **Exact**: yes - 0-ULP, same sums (their measurement, VRAM-constrained cards).
- **Hosts**: all three GPU boxes - T4 x4, P40 and the 9070 XT all run partial-VRAM + RAM-expert decode,
  their exact shape. +1.9-6.2% decode (their numbers; ours unmeasured - the parity/speed run decides).
- **Cost**: M (kernel + parity test). Risk: low.
- **Brief**:
  1. Port the combine-kernel half of #9539 onto verify.cpp's multi-hits path (read `m_ymiss_` pinned
     inside `native_moe_combine_multi_hits_gated/added`; drop the copy for the fused case).
  2. CPU: the existing MoE combine parity gates; nvcc/hipcc compile of the touched kernels.
  3. Card (manager): 0-ULP parity + decode tok/s on T4 and P40 RAM-expert decode, `--expert-cache <N>`
     pinned fixed for the bitwise arms (their note: auto slot counts shift with module size).
  4. Report gain + exactness; default on only if exact and faster (the house rule).

### 3. batch-mtp-passes: the wiring step (int-138a §7.2) - the merged machinery's gate

- **What**: wire the merged-but-unwired `MtpPassRunner` (Basalt #2022's class - MTP drafts in passes
  over the slots instead of one weight re-read per slot a round): the `SAGUARO_MTP_DRAFT_PASSES` read
  (default off), the runner's setup, `pm_verdict`/`pm_collect` and the idle sites re-counted against
  1.3.7's one shared decode step (the branch's wiring spec was written against 1.3.6), regenerate
  `serve/env_switches.py` + classify in `tools/test_repeatable_switches.py`, log `refused()` once,
  decide the pass graphs' `g_mp` profiling slot (NIT-3: kMpGraphs' 17 slots are all taken).
- **Source**: branch `saguaro/q1-batch-mtp-passes` (tip e428f00756, MERGE-WITH-NITS), merged into
  `saguaro/q1-int-138a` at 258c57a88e; the wiring spec is the branch REPORT's section 5 (preserved in
  int-138a's scratch/). 1.3.7 made this universal: every request is slot-drafted now.
- **Exact**: yes - drafts are verified; the review pinned the feature-off path unchanged and the
  feature-off binary carries zero of the runner's symbols.
- **Hosts**: every decode path (multi-chat throughput and the Mac's lone slot-drafted chat). Basalt
  measured +1.32/+3.23/+6.66% at 2/4/8/16 slots; ours should land in that neighbourhood on the T4.
- **Cost**: S-M code + the card A/B gate (int-138a §8.3). Risk: low-med (new runner in the hot path).
- **Brief**:
  1. Implement the wiring per int-138a §7.2 against 1.3.7's single shared decode step; switch read
     default-off; `refused()` logged once; env_switches regenerated + classified.
  2. CPU: `mtp_pass_rows_test` (green three ways on int-138a), the switch-classification tool, py suites.
  3. Card (manager, mangonel): parity - 2/4/8-chat `--batch-mtp` greedy decode =0 vs =1, accepted
     tokens identical arm for arm; the fallback shapes; throughput at 2/4/8 slots; the combination arms
     (SAGUARO_QSA_SPLIT_ATTN, SAGUARO_MTP_HEAD2); HIP on mortar; the VRAM watch at kMaxCached 8.
  4. Confirm the multi-gate hold's acquisition order before passes ever launch (int-138a review INFO-1:
     mtp_pass.cpp:263-264 is the tree's first two-gate hold; no cycle today).

### 4. #2392 IQ1_S shift-and-mask extraction (Basalt ed2dc00b) - wrong-output class + speed

- **What**: replace the register byte/halfword pointer casts on `get_int_b2` results with a
  shift-and-mask `packed_u16` helper (beside `packed_byte`/`packed_s8`): 28 cast-on-register sites in
  iq_kernels.cu including both IQ1_S paths (:259-260, :1115-1116) and the IQ2_XS paths, plus
  mmq_load_tiles.cuh, moe_mmq.cu's q2_kernel and s2_expert_grouped.cu:842. Fixes CUDA 13.2 cicc's
  miscompilation (`cvt.u32.u16` without `& 0xFF` -> table index past 65,535 -> gibberish batched
  prefills) AND is +22.1% on IQ1_S MMQ prefill (293->240 us, their measurement) - the cast forced
  spills; shift-and-mask stays in registers.
- **Source**: Basalt ed2dc00b (#2392, merged upstream; their verification: RTX 5060 Ti, CUDA 13.2).
  IQ1_S is Qwen4's UD-IQ1_S gate/up format (iq_kernels.cu:255's comment).
- **Exact**: yes - bit-exact parity restored, plus the speed.
- **Hosts**: every CUDA build (T4, P40); the HIP build is unaffected by the miscompile but rides the
  same shared-kernel speedup. Urgency gate: which nvcc/cicc the build boxes run - verified on 13.2
  only; if any box runs 13.2, every IQ1_S batched prefill it produces is suspect until this lands.
- **Cost**: 2-4h + the card gate. Risk: low.
- **Brief**:
  1. Port ed2dc00b's `packed_u16` shift-and-mask across the 28 sites (review verified every one at
     this tree) + mmq_load_tiles.cuh + moe_mmq.cu q2_kernel + s2_expert_grouped.cu:842.
  2. CPU: iq_parity / iq_multi_parity / mmq_qwen4_parity sources build; the manager's build-box
     question (nvcc version) answered first if the answer changes urgency.
  3. Card (manager): `mmq_qwen4_parity` is the load-bearing IQ1_S gate (iq_parity/iq_multi_parity carry
     IQ1_M, NOT IQ1_S - review-verified); run it + a timing note on the IQ1_S path.
  4. Report parity + the timing note; bit-exact by construction, so no KL gate owed.

### 5. #2403 prompt-lookup drafter-skip (Basalt 034b14e4 + 79021f4c + 592a551b)

- **What**: skip the MTP drafter launch when prompt lookup holds a long reliable match, without
  freezing the policy. Our serve loop pays `mtp.draft` at the end of every round (generate.cpp:27915,
  verified) even when round N+1's policy picks the lookup window (:27561, verified); the wide_skip
  zero-draft machinery (:27546, :27881-27890, verified) is the ready-made skip. Their three commits:
  the fill test = the window's own room, `observe()` moved out of the drafting guard (a 93% skip rate
  froze the lookup rate), the decision in `replaces_launch()` (grammar-on requests never skip).
- **Source**: Basalt #2403 (all three merged upstream); 1212 §2 row 5's follow-up.
- **Exact**: greedy unchanged by construction - verification is exact for any window (the comment at
  :27884-27887); the suffix window is a point mass keeping the exact-match rule.
- **Hosts**: all - their skip rate reaches 93% on lookup-heavy workloads; our resumes/agent workloads
  (long matches, tool gaps) are the target shape.
- **Cost**: 4-8h audit+port. Risk: medium (the serve loop's draft scheduling).
- **Brief**:
  1. Audit our serve loop's draft-vs-lookup decision (:27561's policy.choose vs :27915's draft) and
     port the three-commit shape: window-room fill test, policy learn-unconditionally, grammar gate.
  2. CPU: the serve suite; the greedy-identity argument holds by construction (exact for any window).
  3. Card (manager, mangonel): engine A/B - greedy tokens identical, decode tok/s + draft-phase time
     on an agent-shaped run (lookup-heavy prompts with tool gaps).
  4. Report the skip rate reached + the tok/s delta; any token diff is a fail, not a report.

### 6. #9485 sampler: NaN/tiny temperature is greedy, not a uniform draw (Strata) - wrong output

- **What**: NaN-safe greedy normalization at the computation sites: treat `!(temperature > 0.0f)`
  (NaN or <= 0) as greedy + an `inv_t` guard. Today a NaN-temperature request takes the sampling
  branch and `inv_t = 0` -> uniform over top-k where greedy was intended; a subnormal temperature
  overflows `1/t` -> garbage logits. **Cover all 17 non-test sites** (the review's NIT-2 list): the
  report's 11 + generate.cpp:26765 (the serve-path per-request greedy flag - where a NaN temperature
  first takes effect), :29845 (df2_greedy_run), verify.cpp:5744, mtp.cpp:829, and the four
  sampler_parity.cpp copies (:38/:74/:221/:351) or the parity test models the old behaviour.
- **Source**: Strata PR #9485 (open; bug present in v0.2.30). Sites verified at this tree:
  sampler.cu:305/:486/:891 (inv_t), :868/:964/:1252/:1350 (greedy tests), generate.cpp:9607/:19994.
- **Exact**: yes - restores greedy intent; no rounding-class change.
- **Hosts**: all (wrong output wherever a NaN or subnormal temperature reaches the engine; NaN leaks
  from client-side computation, tiny from deliberately low temperatures).
- **Cost**: <1 agent-hour + test. Risk: low.
- **Brief**:
  1. Normalize greedy at every site on the 17-site list (`!(t > 0.0f)` = greedy; guard inv_t); mirror
     the sampler_parity.cpp copies so the harness models the fixed behaviour.
  2. CPU: sampler_parity + a NaN/tiny-temperature greedy pin (temp 0, NaN, 1e-40 all argmax).
  3. No card owed (kernel math, CPU-testable); the manager's engine build smoke suffices.
  4. Report the site list closed; the fix is exact by construction.

### 7. #2439 fractional logit-bias key (Basalt 0f7ddf52) - wrong output

- **What**: `:g` -> `:.9g` at BOTH key sites - serve/server.py:2415 (`bias_key`, verified) and
  serve/logit_bias.py:101 (the cached `engine_key`, verified) - they must move together; plus the
  mirrored tests (upstream's test covers one site; pin both, incl. the -99.99999 -> heavy-suppression
  not-ban case and the two-site agreement). The engine maps -100 to -inf (hard exclusion,
  logit_bias.hpp:30, verified), so a client's heavy suppression (-99.99999) silently becomes a token
  ban under 6-digit rounding.
- **Source**: Basalt 0f7ddf52 (#2439, merged upstream).
- **Exact**: cause and size stated - a bias within 1e-6 relative of -100 flips from hard ban to heavy
  suppression (the fix's purpose); 7-9 significant-digit biases shift < 1e-6 relative (a temp-0
  argmax near-tie could in principle flip - the client's exact value being honored); everything else
  byte-identical. The existing test_server.py:767-769 expectations (`logit_bias=7:-100,42:2.5`) hold
  under `.9g`.
- **Hosts**: all (serve-side; no card owed - CPU-only serve tests).
- **Cost**: ~0.5h. Risk: low.
- **Brief**:
  1. `:g` -> `:.9g` at server.py:2415 and logit_bias.py:101 in one commit; pin both sites' agreement
     in the tests (the -99.99999 case, the round-trip, the cached-key copy).
  2. CPU: serve/test_server.py's logit-bias cases + the new pins.
  3. No card owed.
  4. Report the flip analysis (above) with the commit.

### 8. #6315 tool-call argument repair by schema (Strata) - agent reliability

- **What**: serve-side repair of non-strict tool-call arguments against the declared schema (dominant
  shape: a parameter name missing its plural `s`). Our frontend parses calls but passes non-strict
  arguments through unrepaired - `MalformedToolCall` is parse-failure logging only (frontend.py:884
  class, :2193 catch, verified). Their measured loss: 7 refusals/270 and 9/330 tool calls in two
  agentic runs (#6285) - ~3% of agent turns.
- **Source**: Strata PR #6315 (open).
- **Exact**: recovers the call the model meant (cause: argument-name shape mismatch; size: their
  two-run loss rates); no-op when arguments already match the schema.
- **Hosts**: all (agent workloads - Ken's goal; every box runs the same serve frontend).
- **Cost**: M (serve-side frontend). Risk: low.
- **Brief**:
  1. Add the schema-repair pass to the tool-call path (frontend.py's call parsing + the schema
     compile in response_schema.py's vocabulary); repair-then-validate, log what was repaired.
  2. CPU: frontend tests with the missing-plural-s shapes + the no-op-when-matching pin.
  3. No card owed; the manager's agent-shaped smoke run is the field check.
  4. Report the recovered-call rate on the two upstream shapes; the repair is additive (a call that
     already matches is untouched).

### 9. #9493 PleReader: a failed re-open hangs in close() (Strata) - hang

- **What**: 2-line reorder - set `max_inflight` AFTER `free_slots` is filled (ple_reader.cpp:398
  before :402-403, verified), or make close() bail when the file is not open / free_slots is empty.
  Today close()'s drain (`while (m.free_slots.size() < m.max_inflight) ... m.file.wait(c, 64, -1)`,
  :443-446, verified) blocks forever when a re-open fails - trigger: the PLE table past EOF (a
  truncated/corrupt table on session resume), the agent-resume path.
- **Source**: Strata PR #9493 (open; hang present in v0.2.30).
- **Exact**: n/a - availability, no output change.
- **Hosts**: all (serve hang on the PLE re-open path; resumes are Ken's goal).
- **Cost**: tiny. Risk: low.
- **Brief**:
  1. Reorder the open() sequence (free_slots filled before max_inflight is set) or add the close()
     bail; pin with a re-open-with-past-EOF-table test.
  2. CPU: the ple_reader test module + the new pin.
  3. No card owed.
  4. Report the reorder + the test; the hang class closes.

### 10. ac58f5ce41 ling/hy4 Lane multi-GPU race (Maya) - crash class

- **What**: a `call_mu` mutex around `Lane::parallel_for_cfg`'s whole call + ling's stats counters and
  `last_kernel_` made atomic + a dedicated `s_xfer` stream per GPU for the pipelined prefill's
  cross-GPU host-bounce copies + a ~45-line concurrent test. Our tree is the pre-fix shape, verified:
  hy4_lane.cpp:485 writes the shared job state (`p->f = &f` :522, `p->gen.fetch_add` :525) with NO
  caller-level lock; ling's stage_worker threads (ling_model.cu:5443, one per GPU, spawned :5544)
  reach it concurrently (:4506 prefill expert reads, :3161 run_cpu_entries) - two GPUs fetching
  RAM/SSD experts in one block window race the Lane's job state (their failure mode: SIGSEGV,
  "one caller cleared p->f while another's workers dereferenced it").
- **Source**: Maya commit ac58f5ce41 (in the glm/sun-split wave, merged to Maya main in-window by
  8a7a111400).
- **Exact**: none - serialization only; the single-GPU path is unchanged bar an uncontended lock.
- **Hosts**: multi-GPU ling (the 2x/4x T4 boxes). Reachability gate: does any shipped config run ling
  with ngpu >= 2 (the survey's open question 5) - the port is owed either way (the code ships).
- **Cost**: 2-4h. Risk: low. **Licence**: Maya code is idea-only per the plan, but this is a
  crash-class fix in fork-shared files (src/hy4, src/ling are our own lineage) with the #941/#1590
  credited-port precedent - the manager's call.
- **Brief**:
  1. Manager decides the licence question first (credited port vs idea-only reimplementation).
  2. Port the mutex + atomics + s_xfer stream + the concurrent test, adapted to our names
     (SAGUARO_ prefix where switches are named).
  3. CPU: hy4_lane_concurrent (their test, CMake + CI) + the ling stats paths.
  4. Card (manager, a 2-GPU box): pipelined prefill on 8k+ prompts with unpinned host/SSD experts,
     ngpu >= 2 - the race's trigger regime; single-GPU unchanged.

### Verification table (top-10 items, re-grepped at cde67168cb this run)

| # | item | site(s) grepped | result |
|---|---|---|---|
| 1 | watch-stream fix | verify.cpp:5053/:5120; generate.cpp:2497/:20148/:20154/:22148 | all present as cited |
| 2 | #9539 | verify.cpp:2646/:2667/:2672 | copy -> combine shape present |
| 3 | batch-mtp-passes | int-138a's merged tree (not this base); generate.cpp:27915 draft site | wiring owed against this tree's decode step |
| 4 | #2392 | iq_kernels.cu:48/:255/:259-260/:1115-1116 (+ the family's 28 sites); s2_expert_grouped.cu:842 | get_int_b2 + cast-on-register present |
| 5 | #2403 | generate.cpp:27915/:27561/:27546/:27892 | draft-after-verify + wide_skip machinery present |
| 6 | #9485 | sampler.cu:305/:486/:868/:891/:964/:1252/:1350; generate.cpp:9607/:19994 | NaN-unsafe tests + inv_t present |
| 7 | #2439 | server.py:2415; logit_bias.py:101; logit_bias.hpp:9/:26-31 | both `:g` sites + the -100 -> -inf map present |
| 8 | #6315 | frontend.py:884/:2193 (MalformedToolCall); response_schema.py:6/:71 | parse-failure-logging-only shape present |
| 9 | #9493 | ple_reader.cpp:398/:402/:446 | set-before-fill + unbounded drain present |
| 10 | ac58f5ce41 | hy4_lane.cpp:485/:522/:525 | unlocked parallel_for job state present |

## 2. The card-test batch for the already-built work

One build per host from ONE test line: `saguaro/q1-int-138a` with `saguaro/q1-gfx12-q8-onecopy` and
`saguaro/q1-gfx12-ckpt-capture` merged onto it (all three reviewed MERGE-WITH-NITS; the two are small
and disjoint - CHANGELOG/docs adjacency is the only expected friction; if the manager prefers, the
one-copy CUDA path is behaviour-identical and the ckpt-capture table is gfx12-only, so mangonel's
build can be int-138a alone and the two ride mortar's HIP build). If the test line is cut from the
remote's rc7 (`fcea245180`, which already carries the ckpt-capture pullback) instead of this
worktree's base, only int-138a + one-copy need merging - the ckpt-capture content is in the line.
`saguaro/q1-ckpt-reuse-workload` is tool-only - no engine impact, its arms run on any 2-slot build. House box rules: the card-137 hold
first; every arm under five minutes; `--lock-clocks` opt-in (without it the figures carry the +-47%
clock caveat - two clock states on one card moved an unchanged binary's decode that much on paul).

**mangonel (4x T4, CUDA sm_75) - build 1 (int-138a line):**

1. `SAGUARO_LOOP_GUARD_HESITATION` OFF (the shipped default): a stub-loop chat on a small quant runs
   to the cap with nothing detected. (<=5 min)
2. `=1` (via the process env or the config's "env" block - the SERVER_ENV route works): (a) the
   stub-loop repro closes - the thinking closes with the model's own end-of-thinking token, the answer
   follows, the second engine call's sampling identical (no penalty); (b) a real-model thinking smoke
   (GLM / Qwen4 / DeepSeek) shows NO hesitation line on normal thinking; (c) decode tok/s on a normal
   chat, =1 vs OFF - the 128-token rescan must not measurably slow decode. If (a)-(c) pass, the
   manager flips the default. (<=5 min each)
3. `mtp_q4` / `spec_min_p` config arms (the key in the config's args, not env; the config must run
   `--mtp` with drafting on): q4-off vs q4-head first (q4-all/q4-proj if the head moves), then
   minp-05 against the config's standing `--spec-min-p` (0.7 on a Flash-Next config as the setup
   writes it). The figures are the engine's serve lines; the start proof is the serve line's
   `spec_min_p=` figure matching the arm; answer diffs are REPORTED, not failed (exact: false - a
   near-tie can round differently on a T4). (<=5 min per start)
4. ckpt-reuse 2-arm A/B (`tools/qwen4/ckpt_reuse_bench.py`): the 2-slot Qwen4 config, one test copy
   per arm, fresh session folder + fresh logs per arm (the cardrun house rule), BOTH arms
   `SAGUARO_TURN_SAVE_DELAY_S=0` (the 120 s write-behind is the breaker - the 12-12 A/B's identical
   writes are explained by it), arm A `SAGUARO_CKPT_LIVE_REUSE=0` vs arm B `=1`, 6 convs x 4 turns,
   seeded 20-60 s gaps, `--seed 11`. ~4-6 min/arm (`--turns 3` to shorten). **Confirm the log capture
   first (review MEDIUM-1)**: through cardrun the engine log carries the engine's stderr only - the
   RDONE/BRA/PP re-read figures and the serve-side `sess_event` breakdown need the capture confirmed
   before reading; the turn-save MiB growth and the resume TTFT figures are sound without it.
   Pass = arm B's turn-save "already in its file" grows (~118 MiB at the Qwen4-35B geometry) on the
   second-turn-save-on per conversation, `session_mib_written` ends lower than arm A's, `ckpt_use` > 0
   in BOTH arms (6 conversations on 2 slots force takes-over - that figure says the workload evicted,
   not whether reuse fired). If arm B shows no growth: the dropped/skipped turn-save lines first
   (delay not actually 0, budget, min tokens), then `SAGUARO_TRACE` + a `--turns 6` leg.
5. `SAGUARO_MTP_DRAFT_PASSES`: NO arm yet - unwired (§1 item 3). After the wiring step lands, the
   int-138a §8.3 gate applies (parity 2/4/8 chats, fallback shapes, throughput, combination arms,
   HIP on mortar, the VRAM watch at kMaxCached 8).

**mortar (RX 9070 XT, HIP gfx1201) - build 2 (same test line):**

1. HIP compile: `tools/qfn/build_hip.sh scratch/qfn-hip-gfx12` (or the qfn-hip-compile CI job) must
   print `QFN HIP BUILD OK` - the first compile of the one-copy HIP branch and the ckpt-capture
   defaults change (~2-3 min; the only check of those HIP branches that exists off a ROCm box).
2. The start line: `saguaro: gfx12 (RDNA4): 6 exact speed switches on by default` naming `_Q8_PACKED`
   and NOT the four batch rows - the ckpt-capture pullback is live (it is already in the remote's
   rc7 line; this arm proves the build under test carries it). (instant)
3. One-copy arm A (1.3.7 default, two-copy) vs arm B (`SAGUARO_Q8_ONE_COPY=1`, DENSE_MMQ unset):
   expect arm B's load log `saguaro: Q8 one-copy: 50 of 50 ... 510.0 MiB of VRAM freed for the expert
   cache` (M is whatever the load counts) and the expert-cache line back at ~3922 slots (from 3658);
   the SAME greedy prompt on both - coherent answer, no throw (a `no kernel`/`no GGUF blocks` throw
   would mean a reader gap - §2 of the one-copy report says there is none on this configuration).
   Arm B may differ in WORDING where an expert flips VRAM<->CPU - expected, not a fail (the dense
   math is bitwise). Negative check (~1 min): `SAGUARO_Q8_ONE_COPY=1 SAGUARO_DENSE_MMQ=1` must log
   "asked for but no matrix took it" and the cache stay at arm A's count. (<=5 min per arm)
4. The 9070 XT stack A/B (owed since 699ad582e5, re-priced by the pullback): solo + 2 chats, greedy
   tokens equal, the four batch rows on/off - prices the admission-latency share given back (the
   CHANGELOG's whole-table figures: lone chat +12%, 30K reads +13%, two chats -2..-5%).
5. The ckpt-capture repro - the ONE arm exempt from the 5-min rule (mortar took ~5 h of agent traffic
   for one hit, so a clean short run proves nothing either way): long runs of (a) the defaults as
   shipped here (four rows off - should not fire; a hit refutes the odds story), (b) the four rows set
   by hand (the rc3 shape where it crashed), optionally (c) a CUDA host with the four set by hand; or
   the state check (SAGUARO_KV_VERIFY) over b2a2c3360c's 132-mount validation shape. If §1 item 1's
   watch-stream fix lands in 1.3.8: its batch-commit exactness gate rides here (greedy tokens equal
   on/off + the long state-check run).

**paul (P40, sm_61) - build 3 (CUDA 12.x, only where paul runs):** the `mtp_q4` / `spec_min_p` config
arms of mangonel arm 3 (the ledger names T4 + P40 for these; sm_61 CUDA 12.x). (<=5 min per start)

**Mac:** nothing owed by the four branches. The Mac's own card item - the first-temp-0-after-cold-start
divergence confirmation (§3) - is a separate run on whatever rc the observation predates.

## 3. The rest, one line each

**Carry the top 10's class - next candidates:**

- #9486 ConversationCache::put non-transactional publish (Strata, open; FINAL state-corruption on
  bad_alloc; build-then-commit; small) - conversation_cache.hpp:662-671 verified; the first item after
  the top 10 if a slot opens.
- #9599 resolve JSON Schema refs through arrays and encoded names (Strata, open) - our
  `compile_schema` rejects ALL `$ref`/`$defs`/`oneOf`/`allOf` (response_schema.py:6-8 KEYWORDS lack
  them, :71's unsupported check) while the frontend parser understands `$ref`/`oneOf`
  (frontend.py:1088-1096) - an inconsistency that 400s valid agent tool schemas; medium, serve-side.
- #4411 session-file saves: ping-pong blocks + writer thread (Strata, open) - save 110 -> 500+ MB/s,
  byte stream identical (golden format tests pass untouched); resume-adjacent; small-medium.
- #4306 + #4307 session ladder + unload that works (Strata, open, stacked pair) - a 145k-token agent
  conversation warm-restores in ~3 s vs ~2 min cold prefill; directly serves the resume goal; large
  (serve-side; their branch is 16+11 commits).
- #8376 HIP RDNA3 prefill/verify/MTP speedups (Strata, open; claimed bit-identical) - large; low
  confidence for gfx1201 (they measured gfx1100/XTX only; a per-technique audit of our HIP path first).
- #9519 HIP Wave32 V3 decode attention, int8 KV (Strata, open) - our V3 is CUDA-only
  (qsa_decode_attn.cu:374/:481-489); port = compile for HIP wave32 + a parity run on AMD (the author
  did not verify output on AMD); medium; card gate required.
- #9489 QSA top-k register kernel from 2048 blocks (Strata, open) - ZERO code, GPU measure only:
  A/B `SAGUARO_TOPK_REG_MIN_BLOCKS` 7168 (our default, qsa_select.cu:3190-3193 verified) vs 2048 on
  the 9070 XT with 8K-28K prompts; same blocks either way - could ride the mortar batch.
- #9434 native_mmvq Q8_V70 on Turing (Strata, open; reclassified) - the ledger classified the PR's
  Q8G half ALREADY-HAVE (`SAGUARO_SM75_Q8G` default-on, native_mmvq.cu:2980-2988); the Q8_V70 unrolled
  variant is absent (zero hits) - audit first whether our decode runs a 2-4-column dense Q8_0 GEMV;
  +2% decode claim, token ids unchanged; small-medium if it fires.
- #7936 route-resident 256x8 + HC_PERSIST chunking (Strata, open) - ours is hardcoded 512x10
  (native_router.cu:440) though `route_topk<256,8>` exists (:434); OUTPUT-CHANGING (residency-biased
  routing picks different experts); medium-large; gate with text checks.
- #9483 strata-q4-lite: /slots save|restore HTTP surface, also with --parallel (Strata, open draft) -
  our /slots is list-only (server.py:10255-10265); small-medium serve-side.
- #9584 + #8548 loop-adapter exposure (Strata, open) - stale CPU-expert activations on repeated loop
  passes under fetch admission + GDN LoRA value-head order; BOTH gated on: does any fleet profile load
  a loop adapter (generate.cpp:5805/5806)? If yes, audit + their fix pattern.
- Release HIP --kv-grow start race (Strata release 5173db0965, v0.2.30, HIP-only, 32 lines) - audit
  our HIP grow ordering first (layer.cpp:1676-1690 per-array map -> synchronous zero; :1813-1822 async
  fill; expert_cache.cpp:431-459 one-at-a-time grow); a 9070 XT elastic-grow start stress if
  inconclusive. ADJACENT to but distinct from the ledger's B3 below.
- STRATA_PREFILL_YIELD_TOKENS (Strata release 89fb25d6b3, v0.2.30) - engine-side token-budgeted
  mid-chunk prefill yield; our prefill has no engine-side yield (request-level give-way is serve-side,
  server.py:569-591); TTFT-under-load adjacent; audit whether our pipeline can yield (likely large).
- #9482 arena THP slack rule (Strata, open) - our rule is the same "half the arena" (pinned.cu:314)
  but SAGUARO_NO_LARGEPAGES is ON by default since PA9 (pinned.cu:60-69) - safe by default; tiny if
  anyone ever opts in.
- #3552/#3553 helper-GPU expert skip + HIP pinned in-place reads (Strata, open) - audit whether our
  remote/peer path (remote_experts.cpp, peer prefill) has the same shapes; low-medium.
- #7639 Metal verify windows take one-token kernels (Strata, open, opt-in) - Mac is in fleet; audit
  our Metal verify path for the same opportunity; small.
- #9467/#9468 PLE/QSA parity coverage (Strata, open) - test-coverage ideas for ple_reader/qsa_select
  parity harnesses; small.
- #9601/#9480 launcher flag precedence (Strata, open) - CHECK whether user-set flags win over
  config-driven appends in saguaro.py (:11114/:11873/:12338); small if needed.
- #9465/#9466 macOS exec-dir + page sizes in the GGUF stager (Strata, open) - CHECK-low; tiny.
- #9515 HEAD_Q4 (Strata, open, LOSSY) - VRAM lever for 16 GB cards only if full-VRAM packing ever
  needs it (our head is Q6_K, native_head.cpp:21/:80-81); gate with text checks.
- Bench data points, no action, read for the manager: #9555 (P4 sm_61 IQ3_S/IQ3_XXS quality - the P40
  class), #9568 (silent int8-KV fallback with --kv fp16 - check our fallback behavior), #9463 (greedy
  output vs request history; --batch 2 needs --batch-mtp for drafts).
- #2168 fetch policy (Basalt, open; SECURITY) - our server fetches any http(s) URL a request's image
  part names (server.py:3223-3246; the R7 body limit + file:// refusal are in, but no fetch policy /
  public-address pinning); outranks the speed rows if the serve is ever exposed beyond a trusted
  network - Ken's call.
- #2387 bf16-GEMV x2048 straddle-free fast path + wave-fit RB (Basalt 104bfbde, merged; bit-identical
  by construction) - our family (native_bf16.cu:269-340) has neither piece; audit first WHICH call
  site has the small-n_out or straddle shape (their win is n_out=257; the LM head's vocab n_out would
  not fire); 2-4h audit + 4-8h port if it fires.
- #2299 call-markup retry (Basalt 54a12ead, merged) - a reply ending in call markup that is no call
  goes out as text here (the agent loop stops with the markup in its answer); our held/release
  machinery is half-present (server.py:8363-8371); 4-8h; visible behavior change (the retry turn);
  directly on the agent-workload goal - if Ken's loops hit it in the field, it outranks the §2 speed rows.
- #2203 --vision-max-pixels (Basalt, open) - the Qwen4 vision path has no cap (the review corrected:
  the M3.1 path ALREADY carries the cap-and-resize shape, serve/mm3_vision.py:29/:44/:58, and
  tools/vision/inkling2v_patch.py:264-270); 4-8h if taken; the deterministic-resize property matters
  for our picture-hash conversation cache.
- #2413 report a failed free-VRAM reading, name the floor + the fix (Basalt 4c297a65, merged) -
  observability; tiny (our start-path read carries vram_free_mib, generate.cpp:9143).
- Exit-78 config refusal (Basalt 49011836, merged) - a settings refusal the serve never retries;
  cleaner shape for whenever serve config work next happens (our cooldown already prevents the
  hammer, server.py:4515-4528).
- Static CUDA runtime + cuBLAS dlopen-on-first-use (Basalt 3718b7a9/f0c9e5a5, merged) - eliminates
  the mixed-toolkit class outright; invasive; marginal on our Linux fleet once #2280's default is in
  (it is, CMakeLists.txt:242+); a future build-robustness pass.
- Peer/deepseek41 series (Basalt #2398/#2404/#2405 + the sleep all-or-nothing family) - their pack
  formats (STQ/EXL3 v8) are NOT-APPLICABLE; the design reference for the pending peer-copy port keeps
  growing (partial-lend for long prompts, layer-weighted main-card copies, the adaptive bus share,
  exact-blob sizing, sleep-strand refusal); our PeerExperts::open is still complement-only
  (peer_experts.hpp:42-46).
- 06772e4a3 256-thread full-block Q8_0 GR down + vec8 BF16 GEMV (PolyStrata, MIT) - no arch gate in
  the diff; parity-gated port candidate - must preserve the 128-thread reduction order (9f2205e50's
  fix) or it re-opens the GR-parity class; 1-2h + the gr_parity re-run.
- GR reduction-order parity audit (the 9f2205e50 class; maya-poly §1.2) - CPU-only ~1h: read
  gr_parity.cpp's coverage against the GR_FAST=1 default path (default-1 on AMD, fused_gr.cu:1409 -
  our only RDNA4 card runs it), the Q8/staged-down variant, n=1..2 vs n>=3 bands; a found gap moves
  it to FOR-1.3.7-FINAL + a gfx1201 re-run. The only unclosed section-1-class item anywhere.
- SAGUARO_DS4_GRAPHS post-port review sync (Maya aa26509813 + 07939453c0) - our port reads
  `cudaGetLastError()` BEFORE the instantiate (ds4_model.cu:26413-26414) and still writes
  graph_dbg.dot under graphs_debug() (:25882-25883); diagnostic-only on an opt-in feature; ~1h; owed
  before graphs ever nears default-on.
- GLM HIP RDNA3/4 wave for gfx1201 (Maya, ~20 commits: 2.26x dsa_attn, 24K Halo prefill, WMMA MLA
  split, LDS IQ2 kernels, peer-mailbox decode) - IDEA (Maya licence; their RDNA path is not our
  glm_multi.cu); the owed FIRST step is a baseline of OUR GLM-on-gfx1201 speed on the card box;
  wave-scale (days).
- Omni-Tree v2 / SAM / RO15 / L36-early-commit draft-tree cluster (PolyStrata, MIT) - the most
  substantial new speculation idea in the window; design pass first (it interacts with the burst-a/b1/b2
  line and docs/design/burst-edit.md's invariants); the SAM fork threshold alone is ~0.5d with a
  measurable acceptance-rate gain.
- hy4 RDNA3 wave (Maya, 4 commits) - IDEA; the lead+helper heterogeneous split maps onto the 2x/4x T4
  boxes; the half-chunk ping-pong prompt overlap (897ac49e7c) is the most portable single idea
  (scheduling, not kernels); baseline first.
- 8d7f81de59's remaining half - KDA backup on a side stream (Maya) - the event-wait half is
  ALREADY-HAVE (glm_fast_state.hpp:55-65, glm_window.cu:1858-1864); the side-stream half is absent
  (spec_kda_copy on the compute stream, glm_fast_path.cu:9673-9694); 1-2h; load-concurrency,
  output-neutral by construction.
- c663325349 pick_path learns the picks' spread per prompt-size class (Maya ds4) - ours is
  ds4_model.cu:23378; 1-2h; routing robustness for the mixed 2x/4x T4 boxes under load.
- a2d0646474 multi-block DSA top-k + cd9c898d9b Volta rows tier (Maya) - audit first: does any GLM
  rows/DSA path silently require sm_80+ on the T4 (the mvc_mma_* kernels at glm_fast.cu:1676/:1762
  are sm_80-gated by design with a runtime dispatch; the rows path deserves the same audit); 0.5h
  audit + 1-2h if a tier is owed.
- 823d65bef8 verify-row top-k copy-back (Maya #1671; = ledger §2.12) - +6.1% sampled decode on
  gfx1100 top_k 20, CUDA untested; Maya code = idea only; a CPU read of our verify->select readback
  width decides whether there is anything to win (if it is already top-k-only, closes ALREADY-HAVE).
- PLE table page-cache prefault (Maya #1668; = ledger §2.11) - first-run decode 71->137 tok/s cold on
  their rig; Maya idea only; the cold-start throughput axis.
- 1e45e8f49e ROCm Tensile-file setup check (Maya) - a missing Tensile file for gfx1201 is a silent
  slow-GEMM trap; saguaro.py:1576 `rocm_sdk()` is the hook; small.
- Mac: the first-temp-0 request after a cold start diverges (WORK-QUEUE; the queue's one
  wrong-output item; no in-tree record) - confirmation run on the current rc: cold start -> one temp-0
  request -> the identical request again; compare tokens vs a T4 temp-0 reference; the rc2/rc3/rc4
  Metal fixes may already cover it; if it reproduces on the current rc it is a FINAL fix; discharge
  with the gate log either way.
- The ledger's audit cluster (CPU-only): B1 verify-window draft/no-draft token identity
  (verify.cpp:2454-2478); B2 up-poly-1207's five defect classes (16B expert-slot alignment,
  --kv-resident QSA idx_pool OOB at >=32K - we run 256K-1M, MTP draft_input_q4 MMQ crash when prompt
  buffers are lent, block_sum WAR race + DFlash2 window clamp, Qwen4 80K+ multi-turn corruption);
  B3 the HIP elastic-K/V chunk-remap crash (ROCm 7.10-7.13; our AMD box runs ROCm 7.1.0 - audit
  whether expert_cache.cpp:526's give-back shape is reachable there); B4 the Metal hc mixed-tensor NaN
  (our fused_gr.cu likely already carries the handling - verify first); 8-16h total, each finding a
  FINAL fix candidate.
- NT512 on T4/P40 A/B (merged `q1-port-gu-nt512`; bit-identical, 36-probe logits sha256-identical) -
  +4.6/+8.4% decode on 5090/4090; the gain mechanism (fewer blocks than SMs) is exactly the few-SM
  case (T4 40 SM, P40 14 SM); S card run - could ride the mangonel/paul batch.
- BasinKV enablement A/B on the 9070 XT (merged int-136 #83; engines/qfn/src/basinkv/) - their
  9070 XT measurement: 505K context, 8/8 NIAH PASS, MTP decode 76-87 tok/s at 32K-505K, VRAM flat -
  the long-context axis on the only card measured with our exact GPU; opt-in + the KL/NIAH gate.
- DFlash2 card tests (ledger §2.8) - Qwen4 --draft dflash2 greedy identity + acceptance/tok-s A/B,
  DF2_FASTDRAFT A/B/VRAM, the gfx12 DFlash2 defaults A/B (the arch-defaults table's own owed line),
  T4/P40 builds + the Flash-Next OFF-arm bit-identity; the CPU tests are green off-card.
- resume-first card test (ledger §2.6) - a 300K full read running + a cached resume arriving 5 s
  later: the resume's first token under 2 s (was 24.6 s queued + 345 ms read on mangonel 12-11), the
  long read's time unchanged, the new log line present; plus the CUDA + HIP syntax checks owed on a
  toolchain box.
- `SAGUARO_CKPT_LIVE_REUSE` default decision (ledger §2.7) - ~112 MiB/turn of checkpoint state written
  again every turn today (1.3-1.6 TiB/day at the 4x T4 host); on, per-turn garbage halves and
  compaction comes ~2x later; the §2 arm 4 A/B answers it - the decision + one write-volume run after.
- GLM ROUTE_ONE (ledger §2.13; branch `q1-port-maya-630`, unreviewed) - route kernel -24%,
  bit-exact on every GLM card; GLM is not the goal's focus; a review pass first.
- C1 structured-output drafting sources (ledger §2.14; branch `q1-port-strata-c1-drafting`,
  unreviewed, 12-20h) - host draft sources beside the MTP chain for structured output; agent workloads
  emit JSON all day; the C1 bench is NOT in HEAD.
- HIP int8 prompt prefill for gfx12 (ledger §0.4; branch `q1-port-hip-int8-prefill`, unreviewed) -
  x2.03/x2.05 prompt on the gfx1201 class (their R9700 numbers: 4K 1498->3036, 16K 1500->3078 tok/s)
  - the biggest TTFT-under-load item left for the 9070 XT; 40-60h; numerics-changing (opt-in + the KL
  gate, their golden top-1 0.97587 / KL 0.014301); review the branch first, then port against our
  moe_fused_iq / moe_f16_kq staging.
- EP2 two-card (Strata #9420) - WATCH; early draft, modest numbers; our SAGUARO_PEER_HOT is the
  expert-parallel lite already; T4 has no P2P.
- Looped Qwen4 sidecar (PolyStrata dbfda7b9d) - evaluate S first (read the RFC, reproduce the 48->67%
  LiveCodeBench scorecard), port only if it holds, license check first.
- pk1b hunt - the GGUF-layout reader that still expects blocks on Flash-Next (it changed Qwen3.8-Flash-
  Next's output on a P40 once); unblocks one-copy for Flash-Next too; S-M, exact once found.
- Strata #8213 Knapsack (hits/MiB) expert profiles - "up to +42% decode under VRAM pressure on
  mixed-quant packs"; our expert_cache.cpp reads a STRP profile; M, exact (placement only).
- Strata #8529/#8512 NVMe conversation snapshots + OpenZL compression - 11.4-11.8% less disk, 63/63
  cold restores reproduce the first 64 greedy ids; our session_dir.cpp:747 already reads off NVMe; M.
- DS4 #1045 RAM-store per-expert size-class slots - VERIFY first: ds4_store.hpp:170-178's cls_[] size
  classes look like the same shape (drop if so); conditional on the ssd-cache deployment question.
- int-137a §7 follow-ups - merge 12c's deferred #2373-adjacent slot-budget give paths (S-M), 12d's
  #496 reserve-adaptation profile-only cap (S, latent - generate.cpp:8510-8511 at this tree), 8's
  handed-over nits (the branch owner's).
- 1.3.8 release hygiene (int-138a §7.1 + its review's NITs) - the hesitation CHANGELOG bullet sits
  under the released 1.3.6 section; moving it to a 1.3.8 section needs VERSION -> 1.3.8-dev (the
  test_update.py gate pins the top heading to VERSION; the bad7c2a059 dev-bump pattern) and the
  bullet's stale "=0 turns it off" wording; the two stale docstring lines (serve/loop_guard.py:27,
  serve/test_loop_guard.py:260) ride the same move.
- QFN conversation slots 8 -> 4 (DIVERGENCE.md:634-635; RECONSIDER) - the n4 +3.6% figure stands but
  1.3.7's slot-only admission changed the trade (an admission a slot cannot hold waits for room
  instead of falling back to the main context); the manager's call.
- Windows gfx12 prefill cap (#9436) + X3D L3 pool (#9433) - HOLD: no Windows gfx1201 or X3D host in
  the fleet; the caps are one-liners when one appears.

## 4. What changed, files, tests, open questions

**What changed**: one file - this report (`REPORT-shortlist-138.md`, force-added past the shared
info/exclude that names REPORT-*.md at :1159, the house way). No code, no builds, no GPU, no
sub-agents, no questions asked. The survey inputs were read via `git show` and copied to gitignored
`scratch/inputs/` (uncommitted, per the plan's "read via git show, do not commit them").

**Tests run**: none - the plan is code-free ("No GPU, no sub-agents") and names no test module; the
run brief allows only plan-named modules. Everything above was verified by grep/read inside the
worktree at `cde67168cb` (the verification table is at the end of §1; the eight branch reviews' own
re-runs are their records, re-read not re-run).

**Open questions** (the manager's; each gates a shortlist item):

1. **Does 1.3.8 take the watch-stream fix** (§1 item 1), or ship on rc7's pullback-only mitigation?
   The fix is the structural close; its card gate needs a mortar window (greedy-equality + the long
   state-check run) and the manager sequences it against §2's arms.
2. **#2392 urgency**: which nvcc/cicc do the build boxes run? Verified on CUDA 13.2 + sm_120 only;
   our sm_75/sm_61/HIP builds are unverified against the miscompile - if any box runs 13.2, item 4
   jumps the queue.
3. **ac58f5ce41's licence call**: credited port (the #941/#1590 precedent, crash class in
   fork-shared files) or idea-only (the plan's Maya rule)? And: does any shipped config run ling with
   ngpu >= 2 (item 10's reachability)?
4. **Loop-adapter exposure** (#9584/#8548): does any fleet profile load one (generate.cpp:5805)?
   Gates two conditional FINAL items.
5. **The base**: the plan's `saguaro/q1-rel-137` names two trees - the local ref (`cde67168cb`, this
   worktree's base) and the remote ref, now **1.3.7-rc7** (`fcea245180`, 35 commits ahead, carrying
   the ckpt-capture pullback). Every citation here was verified at `cde67168cb`; the surveys' checks
   plus the ckpt-capture report's racing-path comparison say the rc2-rc7 delta moves no finding
   (known `generate.cpp`/`mtp.cpp` line shifts only). Confirm which tree 1.3.8 merges onto - the
   shortlist's §1 briefs cite this tree's lines, the rc7 lines for `generate.cpp` are the +55/+141
   shifts above.
6. **The ckpt-reuse A/B's log capture** (review MEDIUM-1): confirm the engine-log/stdout routing on
   the cardrun wiring before reading the re-read-tokens and sess_event figures (§2 arm 4); the
   turn-save MiB and resume TTFT figures are sound without it.
7. **Production CKPT_LIVE_REUSE firing rate**: the switch fires only when a turn's save lands before
   the next one is written; whether real agent gaps exceed the 120 s write-behind decides how often
   reuse fires without `DELAY_S=0` - the production log (outside this worktree) would answer it.
8. **The Maya "76 PRs" input** (up-maya-poly's open question 1): not reproducible from the public
   repo at fetch time; if Ken's file had a filter, point it at the definition.
9. **The Mac temp-0 item's rc**: if it was seen on rc1-rc3, the rc2/rc3/rc4 Metal fixes likely cover
   it - re-run the gate on the current rc before any fix; the engine's first-request INFO lines answer
   it without a card if Ken has the gate log.
10. **Gyro-M on T4** (#7175): does the fleet want a new model quant (12.2 GB fits a T4's 16 GB
    entirely)? Manager decision before any port work.

**Process**: relative paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`, no `git add -A`;
scratch files under `scratch/`; no attribution trailers (no Co-Authored-By / Claude-Session /
Assisted-by lines); PLAN-shortlist-138.md stays uncommitted (the shared info/exclude names it); no
paths outside the worktree read, listed or written; no GPU touched - the card list is §2's, and the
GPU checks the surveys left (strata §7's ten, maya-poly §4's four, basalt's, the ledger's) are folded
into §1's briefs and §2's arms above.