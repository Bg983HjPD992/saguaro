# REVIEW-RESULT — review-c (one-mode: the pump, reads and restores in the slot, the expert-cache loan)

**Verdict: MERGE-WITH-NITS**

Scope note: the range the brief names (`7e7b4f5207..HEAD`) contains only `REPORT-onemode-review-c.md`; the work
reviewed is the range that report covers, `13977dc7af..7e7b4f5207` (six commits, 24 files), branch
`saguaro/q1-onemode-review-c`, tree clean at `3a9bcfc05a`. The report's own hygiene claims (report :3-4, :203-205:
only the report written and committed in `7e7b4f5207`, force-added past the shared exclude, no attribution lines)
are confirmed. `serve/qfn_engine.py` is hand-maintained source in this tree (file header; the generator
`tools/saguaro/extract_qfn_engine.py` and `engines/qfn/serve/` do not exist here; `3b064de7d9`/`e8fe384819` deleted
the generator), so the brief's generated-file rule is inapplicable and the report's "hand-maintained, cited as-is"
(report :32) is accurate.

## Verification of REPORT-onemode-review-c.md

Every claim was re-checked against the source and the CPU test table re-run. All confirmed.

- **F1 mechanism** (report :36-81) — confirmed. `slot_yarn`'s kill prints only the slot-line `BDONE … length`
  (`engines/qfn/src/program/generate.cpp:17496`), sets `sl.active = false` (:17499), returns 1 (:17500); the window
  layout calls it at :18274 (`yarn_rows && slot_yarn(b, need, stage_quiet) == 2`, the call site this range added —
  `git diff 13977dc7af..7e7b4f5207` shows two older call sites removed and this one added by `2909089ce2`) and skips
  the dead slot at :18279; `fl_verdict`'s `ctl_done` (generate.cpp:17740-17743, one `printf` of `DONE`+`BADM`) and
  `end_read` (:17744-17757, reached only from `fl_verdict`'s nonfinite/cancel paths; `ctl_done` only when
  `sl.lane_ctl`, :17745-17746) are the only control-line lane enders, and no `sl.lane && !sl.active` sweep exists
  (grep). Server side: `BDONE` is a slot line (`serve/qfn_engine.py:703`) routed to `slot_q` (:1270-1273);
  `_control` (:1794, `phase="admit"` :2343) reads only `self.lines` (:1805) and returns only on DONE/BADM/BQ/ERR;
  the slot stays in `slot_claims` (added :2275) so the reaper (needs `b not in self.slot_claims`, :2058) frees
  nothing; a disconnect closes the generator at a heartbeat yield and the `finally` (:2496) runs
  `_drain_control("BADM", 300)` (:2513-2514, def :1882) for the full 300 s, then releases (:2578-2582). The prefit
  argument is correct too: `fl_take` prefits `slot_fit(b, n + 1 + kVerifyMaxT)` (generate.cpp:20870-20872), which
  covers `slot_grow_or_end` but not the separate YaRN-rows allocation `slot_yarn` checks (:17470-17472,
  :17486-17490, vs `slot_fit` :16575). Regression provenance confirmed: `lane_ctl`/`ctl_done`/`fl_take` and the
  current `slot_yarn` call site are introduced by `2909089ce2`; the `BDONE … length` line itself is unchanged in the
  range.
- **F2** (report :83-103) — confirmed. generate.cpp:17496 hardcodes `length`; `slot_grow_or_end` maps the same
  refusal to `ram`/`vram` (:17250); the server's raise set is `("nonfinite","vram")` plus `"ram"`
  (`serve/qfn_engine.py:2489-2493`), so a YaRN-OOM `BDONE` on a decoding slot is returned as a normal completion.
  Pre-existing (the line is unchanged in the range), as the report states.
- **F3** (report :105-123) — confirmed. `STOP` sets `stop_req` (generate.cpp:14801), checked by `sp.should_stop`
  (:14850); the lane checks `sl.stop` (:17770), which only `BSTOP` sets (`adm_bstop`, :19377-19383); the server
  sends `BSTOP` only in the decode loop (`serve/qfn_engine.py:2463-2465`, :2477-2480).
- **The six "checked and sound" areas** (report :134-181) — all re-verified with citations spot-checked: the
  `LoanRoom` gate (`engines/qfn/src/prefill/prefill.cpp:3228`; `lend` generate.cpp:19174; returns :18900/:18912/
  :18963/:19005; `z > j.read_end` refusal :20513-20519; early return :20534; yield keeps the loan :22050-22058;
  refill :22063-22064; `m.borrowed = borrow != nullptr` prefill.cpp:1691; every borrowed prompt path preceded by a
  `lend` at generate.cpp:20314/:21152/:26286), grid checkpoints (`grid_parts`/`grid_collect` generate.cpp:20364-
  20395, the `whole` check a real guard :20387-20388, `checkpoint_save` before `grid_mu` :20371 vs :20377,
  `slot_grid_settle` :20724), the edited chat in its slot (`serve/qfn_engine.py:2662,2674-2683,2700`; `lane_kept`
  generate.cpp:20908-20913; `from_this` :20082-20083; the non-RAII `conversations.guard/unguard` pair :20084-20087
  — the report's observation that `persist_slot`'s return is ignored (:20086) and the pair is not RAII is accurate,
  correctly ranked theoretical, report :127-132), restore validation, the `BRA 0 ram/solo` and `BADM 0 ram/solo`
  fallbacks (generate.cpp:20034-20038, :28246, :28011-28037; `serve/qfn_engine.py:2629-2638`, :2410-2414,
  :2436-2442), and the lock/thread picture (no nested non-reentrant acquire found).
- **Test table** (report :21-29) — re-run, all pass: `serve/test_qfn_slot_alloc.py` 15 tests OK (re-confirmed at
  review time, including the 6 new `EditedChat` tests); `loan_room_test`, `batch_read_test`, `window_plan_test`
  (with the four `engines/qfn/src/spec` TUs), `draft_policy_test`, `suffix_drafter_test`, `controller_test` built
  standalone (`g++ -std=c++17`) and pass.
- **Scope limits** (report :183-189) — acknowledged; the image exclusion spot-checked (generate.cpp:22979 `!bimg`;
  `fl_take` rejects `r.img`/`r.main_only` :20821).

## Findings (by severity)

### 1. SHOULD FIX — F1 is real, but its trigger precondition is narrower than the report states: under default flags a text `BGEN` goes to the queued lane, not the control-line lane

The report (report :46-47) gives the trigger as "a single group (so a `BGEN` takes the control-line lane at
`:22979`, `fl_take(line, true)` → `lane_ctl`)". Under default flags that does not hold:

- `SAGUARO_SLOT_ADMIT` is default-on (`2909089ce2`: `SlotAdmitSetup.asked = true`,
  `engines/qfn/include/strata/program/batch_read.hpp`; generate.cpp:14948 `sa.asked = v == nullptr || atoi(v) != 0`).
- A text `BGEN` for a free slot then runs `adm_decide` (generate.cpp:19318-19357): `ok` (:19320) and
  `direct = slot_admit_direct(false, own, main, gain)` (batch_read.hpp:125-128 — not images → `gain <= 0 ||
  main - own < gain`, gain default 16384) → prints `BQ <slot> 1` (:19355-19356).
- The server turns `BQ 1` into `_admission_wait` (`serve/qfn_engine.py:1862-1865`), and the engine takes the
  **queued** lane: generate.cpp:23021-23022 `if (adm_direct) { if (fl_take(line, false)) continue; … }` —
  `ctl=false`, not the control lane.
- For the report's own scenario (a restored long chat held by a slot, main context idle) `main = 0` and `own` is
  the chat length, so `main - own < gain` always → `BQ 1`. The gain rule fires only when the main context holds
  ≥16384 more of the prompt than the slot — the opposite of a slot-held chat — and for an unedited follow-up that
  is arithmetically incompatible with lane eligibility (lane needs `resume ≥ n-1-2048` with `own ≈ resume`, while
  `main ≤ n-1 < own + 16384`); such a `BGEN` would fall to the old GEN path, not the lane.

The control lane at generate.cpp:22979 (`if (!bimg && !grouped && fl_take(line, true))`) is reached only when
`!adm_direct`, i.e. under: (a) `SAGUARO_SLOT_ADMIT=0` — `adm_take` returns before deciding, so no `BQ` is printed
(generate.cpp:19361-19362) and the server stays in `_control` — a documented off-switch, non-default; or (b)
`SAGUARO_PICTURE_SERIAL=1` (generate.cpp:5022-5025, opt-in) while an image slot decodes with non-identity mrope →
`ok=false` → `BQ 0` (:19320, :19355), then a short text `BGEN` on a free slot takes :22964 → :22979.

F1's hang is therefore real, but the shipping-default configuration reaches the queued lane, not the control lane;
the report's parenthetical and the manager repro (report :195-198) describe a configuration that needs
`SAGUARO_SLOT_ADMIT=0` or the picture-serial edge. This does not lower F1's severity — finding 2 is the
default-configuration variant of the same kill — but the record should carry the correction, and the report's
"manager may rank BLOCKS RELEASE" framing (report :77-81) stands.

### 2. MINOR — the report misses the default-configuration variant: the same kill hangs `_admission_wait` (queued lane)

Under default flags (slot-admit on, fast lane on, single group), the same `slot_yarn` kill during a **queued-lane**
read (`fl_take(line, false)`, generate.cpp:23022; the read is driven by the window layout that calls `slot_yarn` at
:18274) ends with the slot-line `BDONE` only (:17496) before any `BRA 1` — and `_admission_wait`
(`serve/qfn_engine.py:2600-2659`) handles `BRP`/`BRA`/`RHB`/`BRE` only: `BDONE` matches no branch, is consumed, and
the loop has no overall timeout → the request waits forever (heartbeats every 10 s, :2615-2618) until the client
disconnects. Same user-visible hang as F1, different waiter.

On disconnect the consequence is milder than F1's: `phase="queued"` → `finally` :2553-2577 →
`_release_slot_when_done` (:1938+) sends `BSTOP` (ignored by the dead slot) and waits for a `BDONE` already
consumed → the sync wait fails (2.0 s when `slot_keepread`+cancel, else 0) and a background daemon thread holds
`busy[slot]` and `slot_releasing` for up to 600 s (`end = time.monotonic() + 600.0`); the orphan reaper skips
`slot_releasing` members (:2058) → the slot's busy flag lingers up to ~10 minutes per occurrence.

Provenance: the server half is pre-existing — `_admission_wait` is byte-identical at `13977dc7af` (verified with
`git show`; it ignores `BDONE` and has no timeout). The engine half runs through the call site the range added at
generate.cpp:18274; whether the range made a mid-read yarn kill newly reachable for queued reads is not established
here. Either way, **the fix for F1 must cover both waiters**: treat a `BDONE` on a lane slot as the end of that read
(`_control` for the control lane, `_admission_wait` for the queued lane), or have the engine answer a yarn-killed
lane read on the line its waiter reads (`BRA 0 <why>` / `BADM`). Repro correction for the manager: under default
flags the report's scenario hangs `_admission_wait` (heartbeats only; busy flag lingering ≤600 s after disconnect);
to reproduce the report's control-line variant as written, run with `SAGUARO_SLOT_ADMIT=0`.

### 3. NIT — report citation: `adm_lines` is not at generate.cpp:20386-20398

Report observation 6 (report :179) cites "`adm_lines` `:20386-20398`" for the `in_mu`-guarded admission line queue.
That range is `grid_collect`'s lambda (generate.cpp:20384-20395, itself cited correctly in observation 2).
`adm_lines` is defined at generate.cpp:19386 and its guarded call sites are :20610, :21727, :21840, :21859, :22039,
:22787, :22935. The mechanism claim is correct; only the citation is off.

### 4. NIT — stale comment at generate.cpp:19188

The comment still describes `SAGUARO_SLOT_ADMIT=1` as "(pipelined groups, opt-in)" although the range flipped it
default-on and it works on one group (generate.cpp:14948; batch_read.hpp `SlotAdmitSetup`). Cosmetic.

F2 and F3 stand as the report ranks them — MINOR, with the fix notes the report gives; no additions.

## Brief checklist coverage

- **Correctness bugs**: F1/F2/F3 verified as described, with the trigger correction (finding 1) and the missed
  queued variant (finding 2). No further correctness bug found in the range; the loan-room, grid-checkpoint,
  edited-chat, restore and fallback paths re-verified sound (above).
- **Feature OFF / byte-identical paths**: the `vmm.cpp` translation flush (`flush_translations` :411-419,
  `commit_run` :422-423) exists only in the HIP branch — the CUDA branch's `commit_run` (:228-229) is untouched, so
  the CUDA path is byte-identical. `SAGUARO_FAST_LANE` parse (generate.cpp:6843-6851; unset → on iff `!grouped`) and
  `fl_take`'s `fast_lane_max <= 0` → false (:20819) keep lane-off = old path. `SAGUARO_SLOT_ADMIT=0` → no `BQ`, old
  GEN path — note that with `SAGUARO_FAST_LANE` still on, short reads can then take the control lane at :22979 (a
  deliberate combination; the one-mode pump restructure itself is unconditional, no off switch, the range's stated
  intent). `SAGUARO_SLOT_KEEP` was removed by `a84985b2bc` and the `SAGUARO_SLOT_ADMIT` flip is intentional,
  documented in the commit message, `docs/SETTINGS.md`, `docs/FEATURES.md` and the tools tests. Full byte-identity
  of the restructured pump cannot be proven CPU-only — left to the manager's engine build/ctest/on-card A/B.
- **Locks / threads / stdout interleaving**: no nested acquire of a non-reentrant lock found. `grid_mu` is held only
  across `grid_collect`'s in-memory moves (generate.cpp:20384-20395) with `checkpoint_save` before it (:20371 vs
  :20377); `in_mu` guards the admission line queue (`adm_lines` def :19386, calls :20610 etc.); the save runs under
  `conversations.guard/unguard` after `pipe_drain` (:20084-20087). The server's line pump is single-threaded
  (`serve/qfn_engine.py:1270-1276` routes `SLOT_LINES`→`slot_q`, everything else→`self.lines`) and the engine's lane
  `DONE`+`BADM` is one `printf` (generate.cpp:17741-17743), atomic under the stdio lock — no interleaving hazard
  found. `batch_poll`'s wait and non-wait paths (`engines/qfn/src/core/verify.cpp:5170+`) both service the ring and
  detect never-rang / 20 s timeout (NotReady → return 0).
- **Generated-file provenance**: `serve/qfn_engine.py` is hand-maintained in this tree (header; no generator present;
  `3b064de7d9`/`e8fe384819` deleted it), so the brief's "changed only via its source + generator" rule is
  inapplicable; the report cites it as-is and says so (report :32) — accurate.
- **Tests that really exercise the change**: the seven CPU modules re-run and pass (table above);
  `test_qfn_slot_alloc` includes the 6 new `EditedChat` tests for the edited-chat routing. The lane-kill paths
  (F1/F2/F3) have no automated test — consistent with the report's CPU-only scope; on-card confirmation is left to
  the manager.
- **No paths outside the repo, no secrets**: grep of the range's added lines found no absolute paths outside the
  worktree and no secrets/keys/tokens. The report itself uses relative paths only.

## Left to the manager (unchanged from the report, plus the repro correction)

- Engine build + the `ctest` modules needing the CUDA toolkit, including compiling the HIP branch (`vmm.cpp`'s flush
  is HIP-only and was not compiled in this review).
- On-card F1 repro with the correction in finding 2: default flags → queued-lane hang in `_admission_wait`
  (heartbeats only; busy flag lingering ≤600 s after disconnect); `SAGUARO_SLOT_ADMIT=0` (or the
  `SAGUARO_PICTURE_SERIAL=1` edge) → the report's control-line variant (slot stays claimed; ~300 s `_drain_control`
  stall on disconnect). Both need a YaRN-rope model, `SAGUARO_YARN_ELASTIC` on, a short read crossing `yarn_thr`,
  and the expert cache pressured so `qsa_rope_yarn_fit` fails after the give.
- On-card confirmation of F2's truncated `length` finish on a decoding slot and F3's cancel latency, as the report
  lists.
- Full serve suite + GPU-dependent mortar runs.
- The release-ranking decision on F1 (+ finding 2) that the report explicitly hands over (report :77-81); if fixed,
  cover both waiters.