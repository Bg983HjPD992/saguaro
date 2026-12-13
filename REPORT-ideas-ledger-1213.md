# REPORT-ideas-ledger-1213 - the ideas ledger, re-ranked for 1.3.8 (survey; base 1.3.7-rc4)

Run of 2026-12-12 on branch `saguaro/q1-ideas-ledger-1213` at `cde67168cb` (Saguaro 1.3.7-rc4).
Survey only per `PLAN-ideas-ledger-1213.md`: no code changed, nothing built, no GPU touched, no
sub-agents, no questions asked. This report is the only file written into the tree (named-path
force-add past the shared `info/exclude` that names `REPORT-*.md` - `git check-ignore` confirms the
rule, the house way cf. `3ed8498dad`); the PLAN stays uncommitted; the input copies under `scratch/`
(gitignored) stay untracked per the plan's "copy, do not commit".

## 0. Inputs, and the deviations this run discloses

The plan's four inputs, and how this run got each without reading anything outside the worktree:

1. **`/data/llm/docs/PERF-LEDGER.md` (open ideas + Parked near-misses)** - outside the worktree and
   not in this tree or its history: `docs/FEATURES.md:12` says so in as many words, and the
   `k5-qengine-survey` run (`68d33f1477`) recorded the same finding and the same remedy -
   **`docs/DIVERGENCE.md` as the in-tree done/failed/parked register**, every idea checked against
   it. This run does the same: DIVERGENCE.md's per-engine "Measured and not shipped" / "Not taken,
   and the near-misses we keep warm" sections are the parked list (§3a), plus the intake surveys
   below.
2. **`/data/llm/logs/strata/FUTURE-IMPROVEMENTS.md`** - outside the worktree; an in-tree history
   copy exists and was recovered with `git show 96f400192e:FUTURE-IMPROVEMENTS.md` (the 2026-12-03
   version; one item: `SAGUARO_DS4_READ_GROUP`, default off, the 12-03 card trial flat on 4x T4 and
   the RX 9070 XT, and the when-it-can-pay rule) -> `scratch/FUTURE-IMPROVEMENTS.md` (untracked).
   Its one item is carried in §3a.
3. **`plans/q1/CARD-BATCHES.md` (ports waiting for card A/B)** - not in the worktree, not in any of
   the 1165 local branches' trees, not in git history (per-branch `ls-tree` + `git log --all`
   sweeps empty) - the same finding `INT-136-LIST.md:7-14` records for its own run ("the file lives
   at `plans/q1/CARD-BATCHES.md`, outside the repo, with no git copy"). The in-tree stand-in for
   "ports waiting for card A/B" is `INT-136-LIST.md` (the 1.3.6 integration list: what merged, what
   runtime-skipped and why, what waits) plus each port branch's own card list.
4. **The WORK-QUEUE 1.3.8 items** - enumerated inline in the plan itself (one-copy Q8 packing for
   gfx12 (+510 MiB experts on 16 GB), `SAGUARO_CKPT_LIVE_REUSE` default, resume-first scheduling
   follow-ups, batch-mtp-passes, loop-guard-hesitation, port-mtp-runkeys, DFlash2 tests, first temp-0
   request after cold start diverging (Mac)). Each is classified below; the queue file itself was
   neither present nor needed.

Idea sources actually consulted (all in-worktree): `docs/DIVERGENCE.md` (861 lines),
`docs/FEATURES.md`, `CHANGELOG.md` (1.3.6 + 1.3.7 sections), `INT-136-LIST.md`,
`DESIGN-qwen4-dflash2.md`, `docs/design/burst-edit.md`, and the intake surveys recovered from git
history into `scratch/` (the house pattern: report-only branches are never carried into the tree,
`INT-136-LIST.md:391-393`) - `REPORT-up-strata-1207.md` (`14085eb51`), `REPORT-up-maya-1207.md`
(`9a17e3fae`), `REPORT-up-poly-1207.md` (`163400f8c`), `REPORT-up-basalt-1207.md` (`22861ebdc`),
`REPORT-up-smp-1212.md` (`339e27cf71`), `REPORT-int-137a.md` (`1607919e7a`),
`REPORT-resume-first-1212.md` (`ea6b12fe39`), `REPORT-metal-slot-draft-null.md` (`2cb29584b0`).

Method: every item checked against the tree by grep before classification; ALREADY-HAVE carries our
file:line, opened at this HEAD; done items are dropped (the dropped list is §3f so a re-survey does
not re-file them). License per the plan: Strata / PolyStrata / Basalt code is MIT - a credit line in
`NOTICE.md` at port; Project Maya's Attribution License code is idea only - a Maya-sourced item is a
reimplementation of the idea, never a copy (the in-tree Maya ports predate that rule and carry their
own credits; nothing new from Maya is proposed as code here).

Tree facts this ledger rests on (all opened): 1.3.7-rc4's "One decode path for everything"
(`CHANGELOG.md:106-111`; `engines/qfn/include/strata/program/batch_gate.hpp` - `--batch 1` is a mode
of its own, the Mac clamps at `kMetalMaxSlots = 3`), the resume-first admission
(`CHANGELOG.md:105`), the expert-cache auto cap (`CHANGELOG.md:112`), the gfx12 defaults incl.
`SAGUARO_Q8_PACKED=1` (`CHANGELOG.md:38-46`; `engines/qfn/src/core/arch_defaults.cpp:23-46`), and
the 1.3.6 section's `SAGUARO_CKPT_LIVE_REUSE` (`CHANGELOG.md:308`) and `--spec-min-p` 0.7->0.5
(`CHANGELOG.md:306`).

## §0. Top 5 to do next (each a 3-line brief)

**1. Merge `saguaro/q1-batch-mtp-passes` (reviewed MERGE-WITH-NITS, 15 commits, unmerged) and wire it.**
MTP drafts in passes over the slots (Basalt #2022's class): today's per-slot `draft_seq` re-reads the
MTP weights once per slot a round; the passes runner amortizes that across the slots. 1.3.7 made this
universal - every request, the Mac's included, is slot-drafted now (`CHANGELOG.md:71-73`, `:106-111`) -
so the weight re-read class sits on every decode path, and the feature-off binary carries zero of the
runner's symbols (review `e428f00756`). Gate: the review's §6 A/B after the wiring (draft/probability
parity, the refusal shapes, throughput, the switch-combination arms, HIP, the VRAM watch).

**2. Merge `saguaro/q1-port-mtp-runkeys` + `saguaro/q1-loop-guard-hesitation` (both reviewed, small).**
runkeys (Strata #9404): `mtp_q4` + `spec_min_p` in `QFN_KEYS` - the engine flags exist
(`generate.cpp:1075-1076` / `:975`), the setup already writes `--spec-min-p 0.5` (measured +3.7 % on
mortar, `CHANGELOG.md:306`), and upstream's hardcoded 0.5 default is NOT imported (the branch keeps
the engine's 0.0). hesitation (PolyStrata #674): the short-prose-line score that closes the
"Wait." / "Let me check." stalls - 8K-16K+ tokens on the small quants (`REPORT-up-smp-1212` §2.3) -
through the existing close/wrap path, behind its own off-switch (`SAGUARO_LOOP_GUARD_HESITATION`).

**3. Mac: confirm or clear the first-temp-0-after-cold-start divergence (§1 item A) on the rc4 gate.**
It is the queue's one wrong-output item and has no in-tree record (tree + all refs searched); the
rc2/rc3/rc4 Metal fixes (the load-time captures, the slot-drafter null copy) killed the first-window
crash family it may predate. Run: cold start -> one temp-0 request -> the identical request again;
compare tokens (first vs second vs a T4 reference) and read the engine's spec/draft INFO lines for a
first-request path difference. Discharge with the gate log either way.

**4. HIP int8 prompt prefill for gfx12 (up-strata-1207 top-10 #1; branch `q1-port-hip-int8-prefill`,
unreviewed).** Their R9700 (gfx1201-class) numbers: 4K 1498->3036, 16K 1500->3078 tok/s (x2.03 /
x2.05) - the biggest TTFT-under-load win left for the RX 9070 XT, and "AMD = CUDA first-class".
Numerics-changing (int8 activations/weights): opt-in + the KL gate (their golden top-1 0.97587 /
KL 0.014301, 4/4 PASS is the template); ~40-60 h; review the existing branch first, then port against
our `moe_fused_iq` / `moe_f16_kq` staging.

**5. One-copy Q8 packing for gfx12 (WORK-QUEUE item; the mechanism is in-tree for CUDA/Pascal only).**
The gfx12 packed defaults keep a second copy of 50 dense matrices (+510 MiB) - on the 16 GB RX 9070 XT
that is ~7 % fewer expert slots (`CHANGELOG.md:42-45`). The one-copy rule is in-tree
(`engines/qfn/include/strata/kernels/q8_one_copy_rule.hpp`, Qwen4-only by default after pk1's
Flash-Next finding) but `native_q8_0_one_copy()` returns false under `__HIPCC__`
(`engines/qfn/src/kernels/cuda/native_mmvq.cu:2404-2415`): port the HIP side, keep the Qwen4-only
default, extend `q8_one_copy_parity` (it SKIPs on HIP today) and A/B on the card.

## §1. FOR-1.3.7-FINAL (crash / wrong-output class)

**A. Mac: the first temp-0 request after a cold start diverges (WORK-QUEUE; wrong-output; no in-tree
record - searched the tree, all 1165 branch refs and the history).**
Status: unconfirmed observation; the rc it was seen on is unknown. The 1.3.7 Metal fixes may already
cover it: rc2/rc3 made `prepare_rounds` / `reserve_prefill` capture nothing on Metal (`2b749ab465`,
`86f158c7ba` - the start-time captures hit Metal's copy stubs, exit 86), and rc4's
metal-slot-draft-null (`9d95b75ca3`) killed the first-window crash on the slot-drafting path (the
residual-row copy read the verifier's null `final_R_all()` on Metal -
`REPORT-metal-slot-draft-null.md`, opened). If the divergence predates rc4 it is likely the same
family; if it was seen on rc4, the candidate mechanisms, all opened at this HEAD:
- the adaptive MTP draft length kept across requests (`docs/METAL.md:191` - "the same greedy request
  can take a different path"); drafting is verified, so a token move indicts the commit path, not
  the drafter;
- the first-window capture state (`capture_round` / `capture_step`, `engines/qfn/src/core/mtp.cpp`;
  rc4 made Metal skip the capture - the first request is the one whose graph state differs);
- the merge-13 admission change (a request lives in a slot from its first token; on Mac the slot
  drafter reads the window's rows in place, `engines/qfn/metal/src/engine/window.cpp:2709`).
Confirmation run (manager, Mac): cold start, one temp-0 request, the identical request again; tokens
first-vs-second and vs a T4 temperature-0 reference; the engine's own INFO lines say whether the
first request ran a different path. Exactness bar: a temp-0 divergence is wrong-output by definition -
if it reproduces on rc4 it is a 1.3.7-FINAL fix; if it does not, discharge with the gate log.

**B. The audit cluster (CHECK, CPU-only; a finding moves into this section).**
- **B1.** `REPORT-up-smp-1212` §3.3's PolyStrata #660 carry: "a token's bits are the same with
  guesses as without" - their SYCL verify-window bit-stability fix. Our counterpart: audit the
  verify-window routing's draft/no-draft token identity (`engines/qfn/src/core/verify.cpp:2454-2478`,
  the window routing opened at this HEAD - the survey's pointer holds). CPU-only; a found bug moves
  to §1.
- **B2.** `REPORT-up-poly-1207` item 7's five defect classes - the same GGUFs run here, so the
  classes "could exist in ours": `ebd4158ae` 16B expert-slot alignment (16 of 41 UD-IQ2_XS layers had
  `slot_bytes % 16 == 8`, silently disabling the 16B `cp.async` path), `811d80deb` `--kv-resident`
  QSA `idx_pool` OOB at >= 32K (we run 256K-1M), `8161c2835` MTP `draft_input_q4` MMQ crash when
  prompt buffers are lent, `740d1459f` `block_sum` WAR race + DFlash2 window clamp (racecheck our df2
  head reduction), `d72af6801` Qwen4 80K+ multi-turn corruption/SIGSEGV. Audit S-M (8-16 h); each
  finding is a 1.3.7-FINAL fix candidate.
- **B3.** up-strata-1207 #3 (Strata `34b21d389` / #7884): the HIP elastic-K/V chunk-remap crash on
  ROCm 7.10-7.13 / the hip-rx9070 package (their R9700 + RX 6700 XT repro: "the request after any
  context that grew the KV dies"). Our `engines/qfn/src/core/expert_cache.cpp:526` carries the same
  give-back structure ("the elastic K/V: every chunk mapped now; the K/V may later take some of them
  (and give them back)" - the survey's :514 pointer, shifted by 12c/12d); our AMD box runs ROCm 7.1.0
  (k4c's note). Audit whether the remap shape is reachable there; if yes, port their keep-mapped fix
  (S, 4-8 h, exact - a mapping policy, no arithmetic).
- **B4.** up-strata-1207 #10 (Strata `597f5f86a`): the Metal hyper-connection mixed-tensor NaN on
  UD-Q8_K_XL (hc down/inject Q8_0 + up BF16; one `is_q8` test picked the kernels). The survey says
  our `fused_gr.cu` already carries the mixed handling (`a.mixed`, the S26 `SAGUARO_QFUSE` q8_1 image,
  `engines/qfn/src/kernels/cuda/fused_gr.cu:223/:235/:257` - opened), so "the bug may not exist here;
  verify first" (S, 4-6 h if it does).

**Done in the 1.3.7 rc series (so nobody re-files):** Basalt #2373's elastic-shrink residency
(`CHANGELOG.md:75-82`), #2334's deleted-log-folder restart wedge (`:83-89`), #2312's CMake-4.x Debug
default (`:90-96`), the mixed-toolkit cudart/cuBLAS link (`:97-104`), the Metal slot-drafter null
crash (rc4) and the load-time captures (rc2/rc3), the P40 slot-budget order (rc2, `182b58ab5b`), the
picture-slot saves (rc2, `2b2a634c54`), the mapped-copy guard (rc2, `f075af5b59`), and `REPORT-up-smp-1212`
§1's only item (Strata #9449, merged via int-137a 12d, `512274e0de`).

## §2. FOR-1.3.8 - speed and feature items, ranked by gain x confidence / cost

Fleet: 4x T4 sm_75 (mangonel; Qwen4-35B-A3B UD-Q4_K_XL + Flash-Next), P40 sm_61 (paul),
RX 9070 XT gfx1201 16 GB (mortar), Mac Metal. Goal order: throughput for 1-2 chats + agent workloads
(long contexts, resumes), then TTFT under load. Each item: expected gain on OUR hardware, exact or
not (cause + size when answer-changing), agent-hours, risk.

1. **Merge `batch-mtp-passes` + wiring + card A/B** (S-M). Gain: decode throughput multi-chat and on
   the Mac's now-slot-drafted lone chat - the MTP weight re-read is amortized over the slots' passes.
   Exact: yes (drafts are verified; the review pins the feature-off path unchanged and the binary
   symbol-free). Confidence: high (reviewed, `mtp_pass_rows_test` green). Risk: low-med (new runner in
   the hot path; the review's five nits are non-blocking; the wiring's bounds assumption is documented
   and re-checked at capture).
2. **Merge `loop-guard-hesitation`** (S). Gain: agent workloads - the 8K-16K-token hesitation stalls
   close early instead of burning the budget (those tokens stop being generated; the next request's
   TTFT improves). Exact: answer-changing where it fires - by design (the guard's whole point); the
   sampling never changes; structured content (lists/JSON/code) scores 0.0. Confidence: high (ported
   heuristic, PolyStrata's own vectors reproduce, 11 new tests). Risk: low (own off-switch, on by
   default like our guard where theirs is opt-in; threshold 0.65 + the every-128-tokens cadence).
3. **Merge `port-mtp-runkeys`** (S). Gain: per-config `--mtp-q4` (head: +5.5 % decode on sm_86 -
   unmeasured on our cards, the Q8G-path interaction is the open part) and `--spec-min-p` as a config
   key (the setup already writes 0.5). Exact: the keys write flags the engine already reads; defaults
   UNCHANGED (engine 0.0; upstream's 0.5 NOT imported). Confidence: high. Risk: low (the review's
   three nits non-blocking).
4. **HIP int8 prompt prefill, gfx12** (L, 40-60 h). Gain: prompt x2.03/x2.05 on the gfx1201 class
   (their R9700 Ultra measurement; ours unmeasured) - the biggest TTFT-under-load item left for the
   9070 XT. Not exact: new int8 products (neither the FP16 path's bits nor llama.cpp MMQ's) - cause
   and size per their golden: top-1 0.97587 / KL 0.014301, 4/4 PASS; opt-in + our KL gate
   (`tools/qfn/kl.py`). Confidence: medium-high (their gates pass; the kernels are a reimplementation
   against our staging). Risk: medium (new quant path; the branch `q1-port-hip-int8-prefill` is
   unreviewed - review first).
5. **One-copy Q8 packing for gfx12** (M, 8-16 h). Gain: +510 MiB back (~7 % more expert slots) on the
   16 GB RX 9070 XT -> decode via residency. Exact: Qwen4's 190 matrices bitwise on P40 CUDA (pk1's
   finding); Flash-Next keeps both copies until pk1b finds the GGUF-layout reader
   (`q8_one_copy_rule.hpp`) - so Qwen4-only default, as on CUDA. The HIP path needs its own parity run
   (`q8_one_copy_parity.cpp` SKIPs on HIP today) and the card A/B. Confidence: medium. Risk: medium
   (the pk1b blocker class).
6. **resume-first follow-ups** (S card + S-M code if owed). (a) The card test (manager): a 300K full
   read running + a cached resume arriving 5 s later - the resume's first token under 2 s (it was
   24.6 s queued + 345 ms read on mangonel 12-11), the long read's time unchanged, the new log line
   ("its N new tokens ... go ahead of the line the run cannot take") - `REPORT-resume-first-1212` §6.
   (b) The per-slot held-memo if the card test shows line-delivery stalls in a blocked window (§7.5 -
   the scan's cost bound is a judgment call). (c) The CUDA + HIP syntax checks owed on a toolchain box
   (§7.3; this box has neither). Exact: the merged fix is one shared path, no new switch. Gain: TTFT
   for returning chats - the goal's "resumes" axis. Confidence: high the fix is right (merged +
   reviewed), medium the 24.6 s case's queue shape (inferred, §7.6).
7. **`SAGUARO_CKPT_LIVE_REUSE` default decision** (S). Gain: agent disk churn - ~112 MiB/turn of
   checkpoint state written again every turn today (the 1.3-1.6 TiB/day turn saves measured at the
   4x T4 host); on, the bytes are compared against the file's live state and reused - per-turn garbage
   halves, compaction comes ~2x later (`CHANGELOG.md:308`). Exact: by construction (the bytes decide;
   format unchanged; old files read as before). The `session-hash-cost` work (`158862324e`) already
   compare-then-decides the chunks; its open question "SAGUARO_CKPT_LIVE_REUSE's hash side" is the
   same shape. Cost: the decision + one card run confirming the write volume. Confidence: high.
   Risk: low.
8. **DFlash2 tests** (WORK-QUEUE; card time, manager). What is owed, all on cards: (a) Qwen4
   `--draft dflash2` (`SAGUARO_DF2_QWEN4=1`, off) - greedy identity vs the MTP-only arm, the
   acceptance + tok/s A/B (Strata: +26-30 % decode after long prompts on gfx1201/gfx1100,
   `DESIGN-qwen4-dflash2.md` §3), and the window/conf the card actually wants (DESIGN §11.2);
   (b) `SAGUARO_DF2_FASTDRAFT` acceptance/A/B/VRAM (Strata +11.7 % spec decode on a 3090, 100 %
   bit-exact greedy; `CHANGELOG.md:37`); (c) the gfx12 DFlash2 defaults A/B (cap 4 / conf 0.10 -
   measured on mortar: a lone chat +12 %, 30K reads +13 %, two chats -2..-5 %, `CHANGELOG.md:38-46`;
   the arch-defaults table's own comment says the 9070 XT A/B is owed); (d) T4 sm_75 + P40 sm_61
   builds + the Flash-Next OFF-arm bit-identity (`DESIGN` §10). CPU tests in-tree and green off-card:
   `df2_pack_gate_test`, `df2_head_q4_test`, `dflash2_vocab_band_test` (int-137a's off-card runs).
   Exact: greedy identical by construction (the verify window decides every committed token); the
   FASTDRAFT skip is a greedy-run speedup, a sampled run is never skipped. Confidence: high the path
   works (merged, HIP-clean), unknown the gain on our cards.
9. **NT512 on T4/P40 A/B** (S card run). Merged (`q1-port-gu-nt512`, int-136 #81); upstream defaults
   on for cc 12.0/8.9 only; +4.6 % / +8.4 % decode on 5090/4090 (UD-Q4_K_XL / Q6_K_XL), bit-identical
   (the 36-probe logits dump sha256-identical); "our T4 (40 SM) and P40 (14 SM) are unmeasured there,
   and the gain mechanism (fewer blocks than SMs) is exactly the few-SM case" (up-strata-1207 #5).
   Exact: bit-identical. Confidence: medium-high. Risk: low (the default gate is the judgement call).
10. **BasinKV enablement A/B on the 9070 XT** (S card run). In-tree (`engines/qfn/src/basinkv/`,
    merged int-136 #83). Their RX 9070 XT measurement: 505K context, 8/8 NIAH PASS, MTP decode 76-87
    tok/s at 32K-505K, VRAM flat 13.7-14.3 GB (up-poly-1207 #3) - the goal's long-context axis on the
    16 GB card, the only one measured on our exact GPU. Not exact: sparse block selection changes
    attention - cause and size per their policy test; opt-in + the KL/NIAH gate. Confidence: medium
    (their card, their pack). Risk: medium (a new subsystem's policy gate).
11. **PLE table page-cache prefault** (Maya #1668, IDEA for QFN; M if ported). First-run decode
    71->137 tok/s cold, +8 s load (up-maya-1211 §5.4) - the cold-start throughput axis, which the
    goal's "resumes" and the 1.3.7 checkpoint-use logging both point at. Maya code = idea only.
12. **verify-row top-k copy-back** (Maya #1671, IDEA; M). +6.1 % sampled decode on gfx1100 top_k 20,
    CUDA untested (up-maya-1211 §5.3) - the sampled-decode axis (agent workloads sample). Idea only.
13. **GLM ROUTE_ONE** (Maya #630; branch `q1-port-maya-630`, unreviewed; S-M). Route kernel -24 %,
    bit-exact on every GLM card; decode -0.35 % (up-maya-1207 #6 - the survey's own card script
    measures "the route -24 % figure", `7540160c7e`). GLM is not the goal's focus (Qwen throughput
    is); the branch needs a review pass first. Exact: yes.
14. **C1 structured-output drafting sources** (Strata `de8d8c508`; branch `q1-port-strata-c1-drafting`
    unreviewed, 5 commits; the C1 bench `3d765fb03a` is NOT in HEAD; M, 12-20 h). Host draft sources
    beside the MTP chain for structured output (consensus/numeric suffix sources, the MTP tail refresh,
    `--num-draft DIGIT0`); agent workloads emit JSON all day. Exact: yes (drafting is speculative;
    acceptance is verified). Our SuffixDrafter is the lookup-chain drafter (`suffix_drafter.hpp:33`);
    the consensus/numeric sources are the gap.
15. **Windows gfx12 prefill cap** (Strata #9436; S) + **Windows X3D L3 pool** (#9433; M). Host-gated:
    no Windows gfx1201 or X3D host in the fleet (up-smp-1212 §5.4). Their numbers: +31/+37 % prefill
    (9070 XT Windows, `host_limits.hpp:19`'s 6144 vs the Linux 16384 rule), decode 95-118->134-147
    (9950X3D). Hold until a host appears; the caps are one-liners when one does.
16. **EP2 two-card** (Strata #9420; WATCH). Early draft, modest numbers (2x 1080 Ti 68-76->70-84 with
    `--spec 2`); our `SAGUARO_PEER_HOT` (`generate.cpp:5707-5720`) is the expert-parallel lite already;
    T4 has no P2P, so their host-mailbox transport is the only relevant path. Revisit if it matures.
17. **Looped Qwen4 sidecar** (PolyStrata `dbfda7b9d`; evaluate S first, port only if it holds, L).
    Author scorecard LiveCodeBench 48->67 %, AIME 87->93 %; research-stage; verify the adapter's
    license before any port (up-poly-1207 #10).

## §3. The rest, classified

### 3a. The parked near-misses after 1.3.7 (the plan's ask: which combine or got cheaper)

The two 1.3.7 changes this asks about are one change: "One decode path for everything - the main
context's old solo loop is gone, every request is answered by a batch slot" (`CHANGELOG.md:106-111`).
Parked items checked against the tree (grep) and against that change; done ones dropped (§3f).

| Item | Where parked | After 1.3.7 | Status |
|---|---|---|---|
| QFN conversation slots 8 -> 4 (+49 expert slots, n4 +3.6 %) | `docs/DIVERGENCE.md:634-635` | The trade changed: with the solo loop gone every request lives in a slot, and an admission a slot cannot hold waits for room (the room-wait bound, 1.3.6) instead of falling back to the main context - the capacity side (+49 expert slots) is now the only home; the admission-latency side is bounded but real | RECONSIDER - manager's call; the n4 +3.6 % figure stands, the fallback no longer does |
| QFN route tail skip (Q8 solo +13.8 %, Q4 +2.1 %, KL 0.0110) | `DIVERGENCE.md:556-561` | Unchanged - 1.3.7 keeps "the tail-skip default as before" (`CHANGELOG.md:107`); the `--batch 8` disable stands | PARKED (answer-changing, closed 11-15) |
| QFN `SAGUARO_SM75_Q8G_ROWS=4` | `DIVERGENCE.md:628-629` | Unchanged (77K reads -0.08 %, solo +0.61 % - under the bar) | PARKED |
| QFN q8rows-sm75 (Q8_0 dense row kernels, `pr/qfn-q8rows-sm75`) | `DIVERGENCE.md:629-631` | Unchanged (~1 % of decode; the build was rolled back 11-18) | PARKED |
| QFN upmix-sm75 (fused up+mix hyper-connection, `pr/qfn-upmix-sm75`) | `DIVERGENCE.md:631-632` | Unchanged (-0.80 % reads, +0.55 % J/read) | PARKED |
| QFN fetch-overlap (`pr/qfn-fetch-overlap`, exact, solo behind 3/3) | `DIVERGENCE.md:632-634` | Premise stale: measured against the solo loop, which is gone; the slot path shares PCIe with the decode windows - re-measure only if revisited, and now on the slot path | PARKED, re-test cheaper (one build, one A/B) |
| DS4 expert-parallel decode (`SAGUARO_DS4_EP`) | `DIVERGENCE.md:251-255` (parked at -38 % solo) | DONE - rebased by X10 (12-03), live on mangonel's 4x T4 since 12-03: decode solo 12->23, 2 chats 15.7->26.4, 4 chats 16.9->31 tok/s, a 32K read ~5 % slower | DONE (dropped, §3f) |
| DS4 `SAGUARO_DS4_MODULE_WARM` (+5-6 experts, under the bar; in-tree, off unless set or EP is on) | `DIVERGENCE.md:256-257` | COMBINES now: EP is live on mangonel, so the "off unless EP is on" condition is met on the live box - measure on the live EP config (the EP rebase it rode is done) | MEASURE NOW (the switch is in; cheap) |
| DS4 7,7,13,13 split / uneven TP2 / Engram decode partition / read share / `--parallel 8` / Engram O_DIRECT / `SETTLE_FEED` / `COPY_LOCAL` | `DIVERGENCE.md:245-259` | Unchanged (all measured losses or under-bar) | PARKED |
| DS4 `SAGUARO_DS4_READ_GROUP` | `scratch/FUTURE-IMPROVEMENTS.md` (12-03) | Unchanged: flat on 4x T4 (the switch cannot reach the multi-card pipeline - `devs.size() == 1`) and on the 9070 XT (layer-major ran with RAM not the constraint); when-it-can-pay: an all-chunks pass that does not fit host RAM, or a card/file where re-streamed expert bytes set the pace | PARKED (the single-card case untested) |
| GLM FP16 TC prompt path (`pr/glm-fp16tc`) | `DIVERGENCE.md:126-128` | Unchanged (QFN's change does not reach GLM); reads +2.0..2.6 %, n2 -1.7 %, KL at the cap | PARKED |
| GLM `SAGUARO_GLM_MULTI_BOUNDARY=8` | `DIVERGENCE.md:129` | Unchanged (n2-n4 +4.0 % but beside -4.5 %, mean TTFT +1.5 % FAIL) | PARKED |
| GLM shared CPU-lane pool NUMA pinning | `DIVERGENCE.md:123-125` | Unchanged (measured 7.1 vs 16.7 tok/s - a loss) | PARKED |
| MM3 `DECODE_HELP` / `NUMA_POOL` / `--reserve-gb 0` | `DIVERGENCE.md:356-360` | Unchanged | PARKED |
| IK2 Pascal drafting / 4-card drafter split / 8-bit activations in the inexact window | `DIVERGENCE.md:489-493` | Unchanged | PARKED |
| Basalt #2361 (one ring-write launch per layer for a DFlash2 batch commit) | `REPORT-up-basalt-1207` / 1212 §2 | DONE - audited ALREADY-HAVE (the df2-ring-commit audit `50e4d6857f`: `dflash2.cpp:504-512`'s one `df2_kv_ring` call per layer, `dflash2.cu:840-844`'s grid carries the rows; the `pos[]` scatter IS the trick) | DONE (dropped; re-run the count only if DESIGN §8's batch-slot phase is ever ported) |
| Basalt #2022 (MTP drafts in passes over the slots) | 1212 §2 | COMBINES with 1.3.7: all requests are slot-drafted now, so the per-slot weight re-read is universal - this IS the `batch-mtp-passes` branch (reviewed, unmerged) | IN FLIGHT (§2 rank 1) |
| int-137a §7 follow-ups 6-8 (merge 12c's #2373-adjacent slot-budget give paths; merge 12d's #496 reserve-adaptation profile-only cap; merge 8's handed-over nits) | `REPORT-int-137a` §7 (scratch) | Unchanged - the report's own "1.3.8 candidates" | §3d |
| resume-first follow-ups (card test; per-slot memo; syntax checks) | `REPORT-resume-first-1212` §6-7 | Unchanged - the fix merged (`CHANGELOG.md:105`), the confirmations owed | §2 rank 6 |
| burst-c (the prefill-path verifier, designed) | `docs/design/burst-edit.md` | Unchanged - designed, NOT built until the exactness measurement passes; the A/B tool (`tools/card_tests/burst_edit_ab.py`) is committed; the merged decode-side burst line (burst-a/b1/b2) already is the DankAttn shape inside the exactness contract | IDEA (§3e) |

### 3b. ALREADY-HAVE (our file:line, opened at this HEAD)

QFN / engines/qfn:
- Strata #9449 expert-cache auto cap: `cap_auto_cache_slots` (`engines/qfn/include/strata/core/expert_cache.hpp:91-95`) + the auto-branch call; merged int-137a 12d (`512274e0de`; `CHANGELOG.md:112`).
- Strata #9434 Q8G: `SAGUARO_SM75_Q8G` default-on Turing (`engines/qfn/src/kernels/cuda/native_mmvq.cu:2980-2988`), Pascal Q8 (`:1279-1287`), parity harness `mmvq_multi_parity` (`engines/qfn/CMakeLists.txt:1320-1325`).
- Strata #9452 pick_slot re-check: `_held_prefix`/`_held_of`/`_edited_prefix` (`serve/qfn_engine.py:2871-2904`).
- up-strata #4 fused-prefill T4: `SAGUARO_PF_FUSED_SM75` (shipped 1.3.6, `CHANGELOG.md:63-70`; the superset dispatch merged 1.3.7 merge 11; off - the T4 card A/B is owed, int-137a §8).
- up-strata #5 NT512: `q1-port-gu-nt512` merged (int-136 #81); the cc-12.0/8.9 default gate; the T4/P40 A/B is §2 rank 9.
- up-strata #6 MTP VRAM reserve: `q1-port-strata-mtp-vram` merged (int-136 #91, `918f42b88`).
- up-strata #9 IDX_FP16 + lazy RoPE: `SAGUARO_IDX_FP16` (`engines/qfn/src/prefill/prefill.cpp:4708-4716`); `q1-port-idx-fp16-rope-lazy` merged (int-136 #74).
- Strata #9295 block scorer's per-call CTA range + the conflict-free p.v layout (`aaf1cebbd3`, 1.3.6). Strata #9342's decided-once graph verdict (`32d558dd9b`, 1.3.6).
- Basalt #2361 ring-write: ALREADY-HAVE (the df2-ring-commit audit `50e4d6857f`: `engines/qfn/src/core/dflash2.cpp:504-512`, `src/kernels/cuda/dflash2.cu:840-844`).
- Basalt #2373 / #2334 / #2312 / #2280: fixed 1.3.7 (`CHANGELOG.md:75-104`).
- Qwen4 DFlash2 (`SAGUARO_DF2_QWEN4`, 1.3.6, `CHANGELOG.md:150`) + HIP-clean (`:151`) + the two lossless speedups (`SAGUARO_DF2_FASTDRAFT`, 1.3.7, `:37`).
- gfx12 defaults (`SAGUARO_GFX12_DEFAULTS`, 1.3.7, `CHANGELOG.md:38-46`; `engines/qfn/src/core/arch_defaults.cpp:23-46`) - the 9070 XT A/B is owed per the table's own comment.
- Metal slot drafting (`--batch-mtp` on the Mac, 1.3.7, `CHANGELOG.md:71-73`; `batch_gate.hpp`'s Mac arm); one decode path / solo-loop removal (`:106-111`); resume-first (`:105`); loop-guard memo (`SAGUARO_LOOP_GUARD_MEMO`, `:61-62`, `serve/loop_guard.py:338`); the Qwen4 answer-room reserve (`:59-60`, `Service.lowered_think_budget`); the 120 s turn-save write-behind (`:30-36`).
- `SAGUARO_CKPT_LIVE_REUSE` mechanism (1.3.6, `CHANGELOG.md:308`; `engines/qfn/src/core/session_log.cpp:653-691`, `session_dir.cpp:140-142`) - the default decision is §2 rank 7. `--spec-min-p` 0.5 Qwen4 default (1.3.6, `CHANGELOG.md:306`).
- `SAGUARO_MTP_HEAD2` (`engines/qfn/src/core/mtp.cpp:712-717`, opt-in; PolyStrata #673's HEAD2); the curated draft vocab (`data/draft_vocab_qwen4.bin` + `tools/draft_vocab.py`); `SAGUARO_DF2_HEAD_Q4` (its HIP two-rounding guard, `CHANGELOG.md:151`).
- The suffix drafter + copy-ahead skip (`include/strata/spec/suffix_copy.hpp`; the burst-a/b2 line, `docs/design/burst-edit.md`); `SAGUARO_BATCH_MTP` / piped MTP (`SAGUARO_PIPED_MTP_MAX=4`, `DIVERGENCE.md:511-514`); elastic contexts / elastic K/V / slot saves (`DIVERGENCE.md:531-536`); the tail-skip machinery (`tail_skip_rank`, `src/core/expert_source.cpp` - off, §3a).

Maya engines:
- DS4 `DS4_LAYER_YIELD` (`src/ds4/ds4_model.cu:1281-1287`; up-maya #1390, merged); DS4 decode graphs `SAGUARO_DS4_GRAPHS` (`d2e72e25aa`; up-maya #1590); the DS4 CPU-lane flow + LPT + calibration/watchdog fixes (1.3.7, `CHANGELOG.md:56-58`).
- Ling sampler top-k in one pass (`src/ling/ling_main.cu:924-935`; up-maya #1521, 1.3.7 "about 18 % faster").
- HY4_LEND (`q1-port-hy4-lend` merged, int-136 #82); GLM hc3 cooperative-launch deadlock fix (`q1-port-glm-hc3-deadlock` merged, int-136 #84); GLM `SAGUARO_GLM_DEMOTE=all` keep-paid-experts (`src/core/glm_fast_path.cu:7576-7586`; up-maya #960); GLM prompt-lookup drafts (`q1-port-maya-1166` merged, int-136 #85; `CMakeLists.txt:910-913`); Metal PAUSE-keep + snapshot slots (`a9a359a738`; `src/metal/serve.cpp:127`/`:322-330`; up-maya #941+#1687).
- DS4 store per-class size classes (`src/ds4/ds4_store.hpp:170-178`) - looks like up-maya #1045's shape; VERIFY before re-porting (§3d).

PolyStrata / Basalt:
- Tiled QSA indexer + coalesced top-k: ALREADY-HAVE verdict stands (the port-poly-indexer-tiled review `c563d75890`: `block_scores_simt` / `block_scores_multi_body`, `qsa_select.cu`).
- HIP GDN two-columns-a-wave: `gdn_rec_quad2c_kernel`, on by default on both AMD classes (`arch_defaults.cpp`'s gfx12 table; the port-poly-hip-gdn-scan review `babceb61e0` verified it bitwise).
- BasinKV subsystem (`engines/qfn/src/basinkv/`; int-136 #83) - the enablement A/B is §2 rank 10. `--stage-next` gather-ahead: already in HEAD (INT-136 #87's empty-merge note). The hesitation score: the branch, §2 rank 2 (not HEAD yet).

### 3c. NOT-APPLICABLE (why)

- SYCL / Intel Arc items (Strata #9428/#9429/#3551, Poly #659/#661/#630): no SYCL in the build (`engines/qfn/CMakeLists.txt:24-29` mutually exclusive), no Arc card.
- sm_80+ / NVFP4 (Strata #9443 `cp.async`, #7798): no sm_80+ card, no FP4 (T4 sm_75, P40 sm_61).
- GUI/TUI house skips (Strata #9451/#9439/#8682). RL harness (Strata #7136): logprobs exist (`serve/frontend.py:843`), no raw token_ids, no training on the fleet.
- The token-mask 400 class (Strata #4222/#3800): our JSON handling is post-generation validation only (`serve/response_schema.py:1`) - the 400 class does not exist here.
- Basalt's STQ/EXL3 v8 peer series: their pack format; no STQ family in engines/qfn (up-basalt-1212 S3).
- Windows gfx12/X3D items (#9436/#9433): host-gated - no such host in the fleet (up-smp-1212 §5.4); held at §2 rank 15.
- DFlash2 under `--serve`/`--batch`: refused by design (the load gate's `why`, `generate.cpp:7210`-area; `DESIGN-qwen4-dflash2.md` §8 defers Strata's clone-per-slot phase) - not a gap.
- GLM tensor parallel: needs every expert slice in VRAM (`DIVERGENCE.md:133-135`). The Qwen3.6/q36 series: the engine was removed at 1.3.0 (INT-136 skips).
- Strata's q4lite engine items generally: "Strata's Qwen4 engine (`engine/src/q4lite/`) is NOT our `engines/qfn` - a port is a reimplementation of the idea, not a cherry-pick" (up-smp-1212 §0).

### 3d. PORT (beyond §2's ranked list)

- int-137a §7.6: merge 12c's deferred #2373-adjacent slot-budget give paths (its REPORT §6) - S-M.
- int-137a §7.7: merge 12d's finding (1) - the #496 reserve-adaptation path's profile-only cap (`generate.cpp:8454-8475`'s `s2` recompute), if a small-expert-count model ever lands - S, latent.
- int-137a §7.8: merge 8's handed-over nits (O1/O2/O3, L4/L5/N6) - the branch owner's / the manager's.
- up-maya #1045 DS4 RAM store per-expert size-class slots: VERIFY first - `ds4_store.hpp:170-178`'s `cls_[]` size classes look like the shape; if it is the same thing, drop; if not, M, conditional on the ssd-cache deployment question (up-maya-1207 Q3).
- up-strata #2 HIP speculative rounds, one-stream graphs (Strata `032fe60b2` / #7882): CHECK first - 1.3.7's evidence (DFlash2 drafting + slot serving on the 9070 XT, `CHANGELOG.md:38-46`) says spec runs on HIP serve here; their fix was for q4lite's graph config (`STRATA_Q4_GRAPH` + `ONE_STREAM`). Verify with a card run (INFO `spec=mtp` + actual speculation on HIP); if a gap remains, S-M (6-12 h), exact (a graph/stream configuration).
- pk1b hunt (the reader that still expects the GGUF layout on Flash-Next): unblocks one-copy for Flash-Next too; S-M, exact by construction once found (`q8_one_copy_rule.hpp`'s own note).
- Strata #8213 Knapsack (hits/MiB) expert profiles: "up to +42 % decode under VRAM pressure on mixed-quant packs" (up-strata-1207 runner-up); our `expert_cache.cpp` reads a STRP profile - the hits-per-MiB ranking is the improvement. M, exact (placement only).
- Strata #8529/#8512 NVMe conversation snapshots + OpenZL compression (11.4-11.8 % less disk; 63/63 cold restores reproduce the first 64 greedy ids): our `session_dir.cpp:747` already reads sessions off NVMe - the compression is the idea. M.
- Basalt #2385 wide-window hc8/hc_fp8 reads: idea backlog (1212 §2). The Ampere peer expert tier (basalt `e417b8c5`, the 1212 gap): design reference for the pending peer-copy port; our `PeerExperts::open` is still complement-only (`peer_experts.hpp:43-45`) - L, design.
- Strata's Metal decode-kernel series (PR #8201/#8200/#8199/#8193/#8191/#8190: Apple Silicon GEMV/MoE/GDN/QSA + the native MTP draft chain, M2): the Mac's speed axis - L, their numbers are M2's.
- up-maya runner-ups (idea only - Maya code): #1222 Hy4 HY4_PSTREAM (prompt 1.3-1.8x on VRAM-short Hy4 - our 4x T4 Hy4 row), #1414 MM3 chunks pipelined over the layer split, #1024 pinned-host huge pages (AMD compaction stalls), #1219 IK2 six block types (UD-IQ3_XXS on a 16 GB T4).
- Strata #8355/#8354/#8353 SM75 split decode/memory/transport (+1.03/+1.96 % - small, multi-GPU T4 box); #8625/#8624 gfx1201 SwiGLU / Q5_K CPU-GPU placement parity; #8506 STRATA_ISA_FLOOR Pascal sm_61 packaging (partially covered - our build already passes `-DSAGUARO_ISA_FLOOR=avx`, `DIVERGENCE.md` setup/tools #4).

### 3e. IDEA

- burst-c (`docs/design/burst-edit.md`): the prefill-path verifier (DankAttn's 32-256 rows) - designed, NOT built until the exactness measurement passes; the A/B tool is committed (`tools/card_tests/burst_edit_ab.py`); the credit travels in commit bodies (DankAttn, MIT, their numbers are theirs).
- Looped Qwen4 sidecar (up-poly #10): evaluate S first (read the RFC, reproduce the scorecard), port only if it holds, license check first.
- EP2 two-card (Strata #9420): WATCH (§2 rank 16).
- The DFlash2 later phases (`DESIGN-qwen4-dflash2.md` §8 batch slots - Strata's clone-per-slot shape recorded, ~100 MiB/slot; §9's Metal MSL port of Strata's `dflash2.metal`): product changes of their own; MTP stays the Mac's default drafter whatever the M2 A/B says.
- up-poly #1's Qwen4 decode + DFlash2 fusion set (+19-33 % decode on a 4090 D, their 12/12 bit-parity claim): INT-136 #88 records the content already in HEAD (empty merge) - the open part is the card A/B status, not the code.
- The DFlash2 setup-fetch product decision (`DESIGN` §11.1: whether the setup should offer the RadixArk pack with download + sha256, as Strata's Control does).

### 3f. Done since the last ledger pass (dropped - a re-survey must not re-file these)

DS4 EP decode (live on mangonel 12-03); Basalt #2361 (audited ALREADY-HAVE); Strata #9449 (merged
1.3.7); resume-first (merged 1.3.7); solo-loop removal / one decode path (merged 1.3.7); gfx12
defaults (merged 1.3.7); `DF2_FASTDRAFT` (merged 1.3.7); Qwen4 DFlash2 + HIP (merged 1.3.6);
loop-guard memo (merged 1.3.7); answer-room reserve (merged 1.3.7); turn-save delay (merged
1.3.6/1.3.7); `--spec-min-p` 0.5 (merged 1.3.6); NT512 (merged); MTP VRAM reserve (merged);
IDX_FP16 (merged); DS4_LAYER_YIELD (merged); Ling top-k (merged); HY4_LEND (merged); GLM hc3
(merged); GLM_DEMOTE (merged); GLM lookup (merged); DS4 graphs (merged); Metal PAUSE-keep (merged);
BasinKV (merged); stage-next (merged); tiled QSA (already-have); GDN quad2c (already-have);
MTP_HEAD2 (already-have); draft_vocab (already-have); fused-prefill T4 (merged 1.3.6); #9452/#9434
(already-have); Basalt #2373/#2334/#2312/#2280 (fixed 1.3.7); the Metal slot-drafter crashes
(fixed rc2-rc4); p40-slot-budget-order, slot-picture-saves, metal-mapped-copy-q4 (merged rc2).

## Tests run and their results

None. The plan is survey-only ("Survey only, no code, no GPU, no sub-agents") and names no test
module; the run brief allows only plan-named modules, so none ran and none were owed. Every claim
above was checked by grep/read/git inside the worktree at this HEAD; the recovered survey reports in
`scratch/` are the surveys' own runs' records, re-read not re-run.

## GPU / card work left to the manager (no GPU touched here)

- The three branch merges' card A/Bs: batch-mtp-passes (the review's §6 list: parity, refusal shapes, throughput, switch-combination arms, HIP, the VRAM watch), loop-guard-hesitation (a live agent-shaped run with the guard on vs off), port-mtp-runkeys (the `--mtp-q4` arms - q4-off/all/proj/head - and the min-p confirmation on our Q8G path, T4 + P40).
- The DFlash2 lists (§2 rank 8): Qwen4 greedy identity + acceptance/tok-s A/B, DF2_FASTDRAFT A/B/VRAM, the gfx12 defaults A/B (the arch-defaults table's own owed line), T4/P40 builds, the Flash-Next OFF-arm bit-identity.
- resume-first's card test (§2 rank 6a) + the CUDA/HIP syntax checks (§2 rank 6c).
- NT512 on T4/P40 (§2 rank 9); BasinKV on the 9070 XT (§2 rank 10); the `SAGUARO_CKPT_LIVE_REUSE` write-volume run (§2 rank 7).
- one-copy Q8 gfx12: the HIP parity run + the 16 GB card A/B (§0.5); HIP int8 prefill's golden/KL gate after the port (§0.4).
- The §1 audits' card repros if the audits fire: the #7884 ROCm remap repro (B3), the Mac temp-0 gate (A), B1/B2/B4's findings.
- Carried from int-137a §8 (unchanged): merge 13's "nowhere slower than the release before" A/B + the room-wait-bound interaction, merge 12's two-chat Mac A/B + the batch-acceptance test, merge 12c's `expert_cache_segmented_test` shrink/grow checks on a card, merge 12d's `expert_cache_cap_test` via ctest in a GPU-enabled configure, merge 11's T4 fused-prompt A/B, merge 9's `SAGUARO_PA_Q4_PREFETCH` A/B, merge 2's Maya write-behind traffic run, merge 8's splice/turn-reuse A/B, merge 3's DFlash2-on-Qwen4 card run, the whole-branch serve + qfn CPU suites in a GPU-enabled environment, and the full-fleet smoke after 13's card test decides.

## Open questions

1. **The ledger's inputs are reconstructed, not read.** PERF-LEDGER.md, the live FUTURE-IMPROVEMENTS.md, CARD-BATCHES.md and the WORK-QUEUE files are outside the worktree or absent from it (§0); the parked list is DIVERGENCE.md + the recovered surveys. If Ken's ledger differs (an item not in DIVERGENCE, a MANAGER mark, a batch grouped differently), the classification here is the place to correct - the INT-136-LIST precedent applies.
2. **The Mac temp-0 item's rc is unknown.** If it was seen on rc1-rc3, the rc2/rc3/rc4 Metal fixes likely cover it - re-run the gate on rc4 before any fix (§1 A). If Ken has the gate log, the first-request INFO lines answer it without a card.
3. **#9404's min-p semantics**: upstream hardcodes 0.5; our engine default is 0.0 and the setup writes 0.5 for Qwen4 (1.3.6, measured). The runkeys branch keeps the engine default and does not import 0.5 - confirm that stays the policy when the branch merges.
4. **batch-mtp-passes' wiring**: the branch ships the machinery, not the wiring (the review: "the planned wiring keeps it safe"; the feature-off binary carries zero of its symbols). The merge decision includes the wiring + the §6 A/B gate - Ken's call on the slot.
5. **one-copy gfx12's default**: keep Qwen4-only on HIP as on CUDA (the pk1b blocker is CUDA-side evidence; the HIP packed path has not had the Flash-Next reader hunt)? Or run pk1b's hunt first?
6. **HIP int8 prefill**: the branch `q1-port-hip-int8-prefill` is unreviewed - a review pass is owed before the port decision (it is the biggest single AMD item, §0.4).
7. **DS4 #1045**: is HEAD's `cls_[]` per-class store the same thing (then drop), and do our DS4 deployments run `--ssd-cache` (up-maya-1207 Q3 - the condition for the port's value)?
8. **Windows hosts**: #9436/#9433's value depends on a Windows gfx1201 / X3D host being in the fleet - neither is on the hardware list (up-smp-1212 §5.4). Hold or drop?

## What changed, files, commits

- One file written: `REPORT-ideas-ledger-1213.md` (this report), committed named-path (force-added
  past the shared `info/exclude` that names `REPORT-*.md` - the house way; `git check-ignore` queried
  through git only, the external file never read). No source file touched; `serve/qfn_engine.py`
  untouched; no build, no engine, no GPU, no nvidia-smi.
- `scratch/` (gitignored, untracked, per the plan's "copy, do not commit"): `FUTURE-IMPROVEMENTS.md`
  + the eight recovered survey reports listed in §0.
- No sub-agents; no questions asked; relative paths only; no `cd`, no `git stash`, no `git add -A`;
  no Co-Authored-By / Claude-Session / Assisted-by lines.