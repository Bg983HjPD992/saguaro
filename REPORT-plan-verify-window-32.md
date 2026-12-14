# plan-verify-window-32: REPORT - wider verify windows and SpecPolicy on batch rounds

**Date:** 2026-12-14  
**Base:** saguaro/q1-int-1310a (bb4060d8ad)  
**Scope:** DESIGN PLAN ONLY, NO CODE. Two upstream items: #2448 (verify window takes 32 rows) and #2509 (SpecPolicy on full-draft batch rounds and exclude cold graph captures).

## 0. Deviation record

The plan's source report (`/data/llm/saguaro-q1-up-sweep-1213b/REPORT-up-sweep-1213b.md` lines 371-377) is outside the worktree and unreadable under the run rules. The cited issues (#2448, #2509) are not in the tree's git history (searched: `git log --all --oneline --grep="2448\|2509"` empty). The design is written from the tree's own code, the burst-b/burst-b2 design docs, and the plan's enumeration. No upstream PR code was fetched (no `gh api` or `git fetch` attempted - the plan's rules forbid reading outside the worktree).

## 1. What upstream does (from the plan's enumeration)

The plan's FIRST item cites two upstream issues:

- **#2448** "the verify window takes 32 rows" (wider verify - ours is kVerifyMaxT=8)
- **#2509** "enable SpecPolicy on full-draft batch rounds and exclude cold graph captures" (spec policy on batch rounds - beside our batch-mtp-passes wiring, shortlist §1 item 3, and DraftPolicy)

Both are in scope for this report.

## 2. What we already have (file:line)

### 2.1 The wide verify window is already designed and partially built

**Current ceiling:**
- `kVerifyMaxT = 8` (`engines/qfn/include/strata/kernels/verify_kernels.hpp:22`) - the ordinary verify window cap
- `kVerifyWideMaxT = 64` (`verify_kernels.hpp:29`) - the wide window cap, already raised from 16 (burst-b1) to 64 (burst-b2)
- `kVerifyGraphSlots = kVerifyWideMaxT + 1` (`verify_kernels.hpp:33`) - one window-graph slot per width up to the cap
- `kResidentPlanEntries = 512` (`verify_kernels.hpp:38`) - Qwen4's 64 × 8 = 512 fits exactly; a 10-expert geometry's 640 is refused at `Verifier::init`

**The wide window switch:**
- `SAGUARO_BURST_WIDE` (default 0 = off, `verify_kernels.hpp:40-50`) - read once per process, off = byte-identical
- When on, the solo verify window reaches `kVerifyWideMaxT` rows and verification stays exact

**Design documents:**
- `docs/design/burst-b.md` (426 lines) - the wide window design, the attention read study, the piece-by-piece widening plan (§3.1-3.7)
- `docs/design/burst-b2.md` (148 lines) - the ceiling raise to 64, the AIMD bet, the piece-8 finding (the multi-query exact attention kernel is NOT implemented and cannot be made bitwise exact as §3.7 sketches it)

**What burst-b2 delivered (step 1, commit cfdd9e5a1):**
- `kVerifyWideMaxT` 16 -> 64
- `kResidentPlanEntries` 128 -> 512
- `kVerifyGraphSlots` 65
- `resident_plan_kernel`'s warp scan generalized from the fixed 4 warps to `kResidentPlanWarps = kResidentPlanMax / 32` (16 at 512)
- `expert_source.cpp` `kMaxWindowEntries` 256 -> 640
- `pool.hpp` `kMaxSplitMulti` 128 -> 512
- The pool's `split_multi_` buffers now grow on demand in `run_split_multi` / `run_split_multi_native` up to the cap instead of being resized to it in `prepare()`
- `draft_policy.cpp` `kShape[]` extended 4.0..26.0, continuing the per-token slope to the 64 cap
- No engine-side chunking changed: b1's caller-side groups of 8 (`mmvq_columns`, `fused_gr_read_rows`, the s2/native multi entry points, the GDN row chunks, the CPU expert's groups of 8) already walk any n; the split-K paths, `s2_expert_grouped`'s GMAX and the batch/pipeline windows stay at their 8-row caps (a wide window is refused on a non-native layout, the split paths stay gated to n <= kVerifyMaxT)

**What burst-b2 delivered (step 2, commit 35889996c):**
- `SAGUARO_BURST_BET=1` (default off) arms the AIMD bet §3.6 of the design doc describes
- `generate.cpp` arms it in both solo loops only together with `SAGUARO_BURST_EDIT` - no streak, no bet
- The bet's width starts at the ordinary cap (`kVerifyMaxT`); after each round:
  - a **full-width lookup round** that is **profitable** adds a step of 8 toward the cap
  - a **miss** halves the width (floor `kVerifyMaxT`) and holds it for 4 rounds
  - an **ended streak** (an MTP or chained round, or the switch off) resets the width to the floor
- `choose()` and `chain()` work within the bet's ceiling; the MTP window is its own (the engine keeps it at or below the bet's floor)
- `test_repeatable_switches` classifies the switch NEUTRAL
- **Exactness:** Verification is exact for any window width - the bet only chooses *which* window is verified - so the greedy tokens are identical on vs off

**The attention read finding (burst-b2 §3-4):**
- Qwen4's decode attention reads K/V once **per row** (`qsa_decode_attn_batch`'s grid `(n_chunks, n_head_kv, n_q)` with `blockIdx.z` the query row, `qsa_decode_attn.cu:1034`, per-row offsets `:163-168`)
- A T-row window reads T × 4.006 MiB per QSA layer - 2.5 GiB at T=64 over the 10 QSA layers, linear in T and flat in context
- burst-b2 makes T=32/64 windows *legal and rare* (the bet keeps them to profitable bursts); it does not make them *cheap*
- **The multi-query exact attention kernel (piece 8) is NOT implemented and cannot be made bitwise exact** as the design doc §3.7 sketches it - the per-row chunk groupings cannot be shared across rows without changing the partials' grouping and the fmaf chain (burst-b2 §4, the finding)

### 2.2 DraftPolicy and the bet

**DraftPolicy:**
- `engines/qfn/include/strata/spec/draft_policy.hpp:25-158`
- `kMaxT = strata::kernels::kVerifyWideMaxT` (`draft_policy.hpp:29`) - the tables reach the wide verify window's cap
- `choose(int t_mtp, int lookup_k, int match)` (`draft_policy.hpp:40`) - picks the MTP's window or a lookup window
- `observe(bool lookup, int t, int accepted, int match, double round_ms)` (`draft_policy.hpp:42`) - after the round, teaches the policy
- The policy learns both sides online and compares expected committed tokens per millisecond
- It only chooses which drafts to verify: the output is unchanged

**The AIMD bet (burst-b2 §2):**
- `SAGUARO_BURST_BET=1` (default off) arms the bet
- The bet's width starts at the ordinary cap (`kVerifyMaxT`) and only a burst raises it
- `set_bet(bool on)` (`draft_policy.hpp:121`), `bet()` (`:122`), `bet_width()` (`:124`)
- `bet_update(bool lookup, int t, int accepted, int match, double round_ms, double priced)` (`draft_policy.hpp:130`) - private, the AIMD update
- `bet_reset()` (`draft_policy.hpp:131`) - private, resets the width

**The burst streak:**
- `SAGUARO_BURST_EDIT` arms the streak trigger
- Back-to-back FULL lookup windows (t at the policy's cap) with no MTP draft in between mark a copy burst
- `kBurstStreak` of them in a row make `burst_active()` true (`draft_policy.hpp:108`)
- The engine raises the suffix drafter's burst-edit re-lock while it is

### 2.3 The batch-mtp-passes wiring

**Current batch MTP drafting:**
- `SAGUARO_MTP_DRAFT_PASSES` (default off, `engines/qfn/src/program/generate.cpp:7236-7243`)
- A batch round's MTP drafts run in passes over the drafting slots (`MtpPassRunner` - mtp_pass.hpp's rules) instead of one weight re-read per slot a round
- The runner is set up beside the slot drafters' graphs; with the switch off it is never touched and the path is byte-for-byte the per-slot one

**The pass runner:**
- `strata::core::MtpPassRunner mtp_pass_runner;` (`generate.cpp:7244`)
- `bool mtp_pass_ok = false;` (`generate.cpp:7245`) - the runner is set up (the switch on and its setup succeeded); false: every round goes slot by slot
- `mtp_pass_idle()` (`generate.cpp:7251-7253`) - the pass runner's idle where the slot drafters' idle is checked

**The batch path:**
- `generate.cpp:18879` - SAGUARO_MTP_DRAFT_PASSES: the window's drafting members gathered into one MtpPassRunner::Round
- `generate.cpp:19015` - the runner owns this group's round - one poll lands every member's drafts

### 2.4 DraftPolicy is already used in the batch path

**The solo loop is gone (PLAN-solo-loop-removal):**
- `generate.cpp:6880-6884` - "the solo decode loop is gone - --serve answers in batch slots"
- `generate.cpp:7101-7117` - `--batch 1` is a mode of its own - one slot answers every request in turn

**DraftPolicy in the batch path:**
- `generate.cpp:28004` - `policy.choose(T, k, sfx_match)` - the policy picks the window in the batch path
- `generate.cpp:30419/30438/30447` - more `policy.choose` calls in the batch path
- `generate.cpp:28384-28389` / `:30628-30630` - `policy.observe` and `policy.observe_probs` in the batch path

**Conclusion:** DraftPolicy is already enabled on batch rounds. #2509's "enable SpecPolicy on full-draft batch rounds" is already done.

### 2.5 Cold graph captures are already excluded from the policy's cost measurements

**The cold graph capture problem:**
- The first use of a window width captures its graph (`verify.cpp:3283-3295`, lazy capture-on-first-use)
- That round's cost is much higher than the steady-state cost (the graph capture dominates)
- If the policy measures that round, it prices the width out of use

**The exclusion (already implemented):**
- `DraftPolicy::set_robust(true)` (`draft_policy.hpp:64`) arms the exclusion
- `clamp_sample(int t, double ms)` (`draft_policy.cpp:134-144`) excludes the cold capture:
  - Line 137-141: if `cost_n_[bk_][t] == 0` (first use of that width), it returns the known cost from other widths instead of the measured cost
  - Line 138: "the first use of a width captures its graph: that round says nothing about its cost, the guess from the other widths stands in"
  - Line 143: otherwise, it clamps the sample to at most 2× the known cost (a slow round only overstates, never understates)

**Where set_robust is called:**
- `generate.cpp` - the engine calls `policy.set_robust(true)` when `SAGUARO_SPEC_COST` is on (the context-position-aware cost tables)

**Conclusion:** Cold graph captures are already excluded from the policy's cost measurements via `clamp_sample` when `set_robust(true)` is on. #2509's "exclude cold graph captures" is already done.

## 3. The design for us

### 3.1 #2448: the wide verify window (T up to 64)

**The gap: T=32 is not the ceiling, it's a bet width.**

The plan's #2448 says "the verify window takes 32 rows". Our ceiling is already 64 (`kVerifyWideMaxT`), and the AIMD bet can reach 64 during a profitable burst. **T=32 is not a new ceiling - it's one of the bet's intermediate widths.**

The bet's width sequence (burst-b2 §2):
- Start: `kVerifyMaxT` (8)
- Additive increase: +8 per profitable full-width round
- Multiplicative decrease: halve on a miss, floor at 8
- Cap: `kVerifyWideMaxT` (64)

So the bet can reach 16, 24, 32, 40, 48, 56, 64 - **32 is already legal under the bet**.

**What #2448 might mean: the bet's 32-row width is not profitable on our cards.**

The plan's enumeration says "wider verify - ours is kVerifyMaxT=8". The parenthetical suggests the plan's author thinks we're stuck at 8. But we're not - we have the wide window and the bet. The question is: **does the bet's 32-row width actually pay off on T4 x4 / P40 / RX 9070 XT / Metal at 1-2 chats with agent workloads?**

**The attention read cost (burst-b2 §2-3):**
- At T=32, a window reads 32 × 4.006 MiB = 128.19 MiB per QSA layer
- Over 10 QSA layers: 1.25 GiB per window (vs 320.5 MiB at T=8)
- The reads scale linearly with T, not with context (QSA is sparse, the selection saturates at 2051 cells)

**The bet's profitability rule (burst-b2 §2):**
- A full-width lookup round is profitable if:
  - the committed tokens are at or above the round's expectation `1 + q + ... + q^(t-1)` from the match bucket's lookup rate
  - the round is within its priced cost plus 25% (`round_ms <= priced * 1.25`)
- A miss halves the width and holds it for 4 rounds

**The risk:** on cards where the attention read is the bottleneck (T4, P40), the 32-row window's 4× K/V read may outweigh the 4× draft coverage, and the bet will never climb past 16 or 24. On cards where the attention read is cheap relative to the expert routing (RX 9070 XT, Metal), the 32-row window may be profitable.

### 3.2 #2509: SpecPolicy on batch rounds and cold graph captures

**Both are already implemented:**

1. **SpecPolicy on batch rounds:** DraftPolicy is already used in the batch path (`generate.cpp:28004/30419/30438/30447`). The solo loop is gone (PLAN-solo-loop-removal), and --serve answers in batch slots. The policy picks the window in the batch path, and the policy observes the round's outcome.

2. **Exclude cold graph captures:** `DraftPolicy::set_robust(true)` arms the exclusion, and `clamp_sample` (`draft_policy.cpp:134-144`) excludes the cold capture: the first use of a width (when `cost_n_[bk_][t] == 0`) returns the known cost from other widths instead of the measured cost. The engine calls `policy.set_robust(true)` when `SAGUARO_SPEC_COST` is on.

**No code change is owed for #2509.**

### 3.3 The design: measure the bet's width distribution on the manager's cards

**No code change is owed.** The bet is already implemented and tested (burst-b2 §2, the unit checks pass standalone, the copy-corpus simulation pins the identity). The question is empirical: **on the manager's cards, what widths does the bet reach during agent workloads, and are they profitable?**

**The measurement:**
1. Run the agent workload corpus (the manager's `scratch/burst-b2/run.sh` or equivalent) with `SAGUARO_BURST_EDIT=1` and `SAGUARO_BURST_BET=1`
2. Trace the bet's width per round (`SAGUARO_SPEC_TRACE` or a custom env switch)
3. Record the width distribution: how many rounds at 8, 16, 24, 32, 40, 48, 56, 64?
4. Record the profitability: how many rounds climb, how many halve, how many hold?
5. Record the speed A/B: `SAGUARO_BURST_BET=0` vs `=1`, tok/s per card

**The gate:**
- If the bet never climbs past 24 on T4/P40, the 32-row width is not profitable on those cards - no change owed
- If the bet climbs to 32-48 on RX 9070 XT/Metal and the speed A/B is positive, the bet is already delivering the gain - no change owed
- If the bet climbs to 32 but the speed A/B is negative, the attention read is the bottleneck and piece 8 (the multi-query kernel) is owed - but burst-b2 §4 proved piece 8 cannot be made bitwise exact, so the alternative is a lossy approximation (the design doc's shared-selection variant) or a different kernel shape

### 3.4 The alternative: raise the bet's step size

If the bet's +8 step is too slow to reach the profitable width, the step size could be raised (e.g. +16 instead of +8). But this is a tuning change, not a design change, and it should be decided by the measurement, not by speculation.

### 3.5 The files and switches

**Files:**
- `engines/qfn/src/spec/draft_policy.cpp` - the bet's update logic (`bet_update`), the cold-capture exclusion (`clamp_sample`)
- `engines/qfn/src/program/generate.cpp` - the bet's arming (the solo loops, `:7236-7253` for the pass runner, the burst streak arming), the policy's use in the batch path (`:28004/30419/30438/30447`), `set_robust(true)` under `SAGUARO_SPEC_COST`
- `docs/design/burst-b2.md` - the bet's design

**Switches:**
- `SAGUARO_BURST_WIDE=1` - the wide window (already off by default)
- `SAGUARO_BURST_EDIT=1` - the streak trigger (already off by default)
- `SAGUARO_BURST_BET=1` - the AIMD bet (already off by default)
- `SAGUARO_SPEC_COST=1` - the context-position-aware cost tables and the cold-capture exclusion (already off by default)
- `SAGUARO_SPEC_TRACE` - the round trace (for the measurement)

**No new switches are owed.** The measurement uses the existing switches.

### 3.6 How it fits the one shared decode step

The bet only chooses which window is verified - the verify window itself is exact for any width, and the commit is exact for any width. The one shared decode step (the batch round) calls `DraftPolicy::choose()` to pick the window size, then runs the verify window at that size. The bet's width is just the ceiling `choose()` works under; the policy's own expectation still makes the final call within the ceiling.

**The batch path:**
- `SAGUARO_MTP_DRAFT_PASSES` arms the pass runner for batch rounds
- The pass runner's rounds use the same `DraftPolicy::choose()` as the other batch rounds
- The bet's width is the same for all batch rounds (the policy is one instance per engine)

**The cold graph captures:**
- Window graphs are captured per window size 0..T (`verify.hpp:678-679`, `kVerifyGraphSlots = kVerifyWideMaxT + 1`)
- Lazy capture-on-first-use is the current behaviour (`verify.cpp:3283-3295`)
- A wide window's first use captures its graph; the policy's `set_robust(true)` (`draft_policy.hpp:64`) makes `clamp_sample` exclude the cold capture from the cost measurement, so one capture cannot price a width out of use

## 4. Risks

### 4.1 The attention read is the bottleneck on T4/P40

The T4's memory bandwidth is 652 GB/s (the P40's is 347 GB/s). At T=32, a window reads 1.25 GiB of K/V over 10 QSA layers. The read time is:
- T4: 1.25 GiB / 652 GB/s ≈ 1.92 ms
- P40: 1.25 GiB / 347 GB/s ≈ 3.60 ms

The verify window's other costs (the expert routing, the GDN recurrence, the commit) are already 10-20 ms on these cards, so the attention read is 10-20% of the round at T=32. **The risk is that the 4× draft coverage does not outweigh the 4× read cost, and the bet never climbs past 16 or 24.**

### 4.2 The RX 9070 XT's L2 cache does not remove the work

The RX 9070 XT's L2 cache is 128 MiB (the T4's is 4 MiB, the P40's is 6 MiB). At T=32, the window's selections overlap, so the second reader of a cell often hits L2. But the reads are still issued per row, and L2 does not remove the work or the latency chain (burst-b §1). **The risk is that the L2 hit rate is high but the issued reads are still the bottleneck.**

### 4.3 The Metal path is untested

The Metal path (`engines/qfn/metal/`) is a separate target and is not built on this Linux host. The bet's width distribution on Metal is unknown. **The risk is that the Metal path's attention kernel has a different read pattern and the bet's profitability is different.**

### 4.4 The agent workloads are not representative

The plan's enumeration says "1-2 chats with agent workloads". The agent workloads may have a different burst pattern than the copy-corpus simulation (the tool-markup-beside-call leak, the tool outputs, the system prompts). **The risk is that the copy-corpus simulation overestimates the bet's profitability on agent workloads.**

## 5. Expected gain

### 5.1 T4 x4 (sm_75, the home class)

**Low gain.** The T4's memory bandwidth is the bottleneck. The bet's 32-row width reads 1.25 GiB of K/V per window, which is 1.92 ms at T4's bandwidth. The verify window's other costs are 10-20 ms, so the read is 10-20% of the round. The 4× draft coverage may not outweigh the 4× read cost. **Expected gain: 0-5%, likely 0%.**

### 5.2 P40 (sm_61, the low-bandwidth card)

**Negative gain.** The P40's memory bandwidth is 347 GB/s. At T=32, the read is 3.60 ms, which is 20-30% of the round. The 4× draft coverage does not outweigh the 4× read cost. **Expected gain: 0% or negative (the bet halves the width and holds it).**

### 5.3 RX 9070 XT (gfx1201, the RDNA4 card)

**Medium gain.** The RX 9070 XT's memory bandwidth is higher than the T4's, and its L2 cache is 128 MiB. The read may be cheaper, and the L2 hit rate may be high. **Expected gain: 5-15%, if the bet climbs to 32-48 and the drafts hold.**

### 5.4 Metal (M2 Max, the unified memory card)

**Unknown.** The Metal path is untested. The unified memory may make the read cheaper (no PCIe transfer), but the attention kernel's read pattern is unknown. **Expected gain: 0-10%, unknown.**

### 5.5 The agent workloads

**Unknown.** The agent workloads may have a different burst pattern than the copy-corpus simulation. **Expected gain: unknown, the measurement is owed.**

## 6. Cost in hours

**0 hours of code change.** The bet is already implemented and tested. The cost is the measurement:

- **Card measurement:** 2-4 hours per card (the manager's time)
  - T4 x4: 2 hours (the bet's width distribution, the speed A/B)
  - P40: 2 hours (same)
  - RX 9070 XT: 2 hours (same)
  - Metal: 2 hours (same, if the Metal path is built)

- **Analysis:** 1-2 hours (the width distribution, the profitability, the speed A/B)

**Total: 6-10 hours of the manager's time, 0 hours of coder time.**

## 7. The card test that would prove it

**The test:** the manager's card script `scratch/burst-b2/run.sh` (or equivalent), with:
1. `SAGUARO_BURST_EDIT=1` and `SAGUARO_BURST_BET=1`
2. The agent workload corpus (the manager's choice)
3. `SAGUARO_SPEC_TRACE` or a custom env switch to trace the bet's width per round
4. The speed A/B: `SAGUARO_BURST_BET=0` vs `=1`, tok/s per card

**The gate:**
- If the bet never climbs past 24 on T4/P40, the 32-row width is not profitable on those cards - no change owed
- If the bet climbs to 32-48 on RX 9070 XT/Metal and the speed A/B is positive, the bet is already delivering the gain - no change owed
- If the bet climbs to 32 but the speed A/B is negative, the attention read is the bottleneck and piece 8 (the multi-query kernel) is owed - but burst-b2 §4 proved piece 8 cannot be made bitwise exact, so the alternative is a lossy approximation or a different kernel shape

## 8. Open questions

1. **What is the bet's width distribution on the manager's cards during agent workloads?** The measurement is owed (#2448).
2. **Is the 32-row width profitable on any card?** The speed A/B is owed (#2448).
3. **Is the attention read the bottleneck on T4/P40?** The width distribution will answer this (if the bet never climbs past 24, the read is the bottleneck).
4. **Is the RX 9070 XT's L2 cache removing the work?** The width distribution will answer this (if the bet climbs to 32-48, the L2 is helping; if not, the issued reads are still the bottleneck).
5. **Is the Metal path's attention kernel different?** The Metal path is untested; the measurement is owed.
6. **Are the agent workloads representative?** The manager's corpus is the gate.
7. **Is `SAGUARO_SPEC_COST` on by default in the manager's runs?** If not, the cold-capture exclusion (`clamp_sample`) is not armed, and the first use of each width prices it out of use. The measurement should confirm the switch is on.

## 9. Bottom line

**No code change is owed for either #2448 or #2509.**

**#2509 (SpecPolicy on batch rounds and cold graph captures):** Both are already implemented. DraftPolicy is already used in the batch path (`generate.cpp:28004/30419/30438/30447`), and the cold-capture exclusion is already armed via `set_robust(true)` and `clamp_sample` (`draft_policy.cpp:134-144`) when `SAGUARO_SPEC_COST` is on.

**#2448 (the verify window takes 32 rows):** The wide verify window (T up to 64) and the AIMD bet are already implemented and tested. T=32 is already legal under the bet. The question is empirical: **on the manager's cards, does the bet's 32-row width pay off during agent workloads?** The measurement is 6-10 hours of the manager's time, 0 hours of coder time. The gate is the speed A/B: if the bet climbs to 32-48 and the A/B is positive, the bet is already delivering the gain; if the bet never climbs past 24, the 32-row width is not profitable on those cards.

The plan's #2448 "the verify window takes 32 rows" is already legal under the bet. The alternative - raising the bet's step size from +8 to +16 - is a tuning change, not a design change, and it should be decided by the measurement, not by speculation.

**The one change that is owed is the measurement, and it is the manager's.**