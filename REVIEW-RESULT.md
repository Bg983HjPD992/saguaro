# REVIEW-RESULT - plan-qwen4-ep (design-only: expert-parallel Qwen4 on engines/qfn)

**Verdict: MERGE-WITH-NITS** - one NIT (a weak citation, DESIGN-qwen4-ep.md:10), three INFOs. No
correctness findings. The deliverable is a design document and the plan says DESIGN ONLY, so there is
no code to review for bugs, locks, threads, feature-OFF byte-identity or generated files; what is
reviewed is the document's coverage of the plan, the accuracy of its ~70 file:line citations, its
arithmetic, and the report's honesty about what was and was not done. All of that holds.

## Scope

`git diff 482bf006e05f4410fa4501245d7d1528f2b0156d..HEAD` - 6 commits, two new files, +967/-0:

| commit | content |
|---|---|
| `a7a9ae1425` | DESIGN-qwen4-ep.md step 1 - how the QFN decode step runs today |
| `fae2817e74` | step 2 - how DS4's EP works |
| `889ba5c56d` | step 3 - the options and estimates |
| `06c489c3ac` | step 4 - recommendation, switch, exactness, other backends, steps; §5, §6 |
| `a7ddfec0df` | the review pass (corrected citations, summary aligned) |
| `00e7815c44` | REPORT-plan-qwen4-ep.md |

Nothing under `src/`, `engines/`, `serve/`, `tools/`, `tests/`, `docs/`, `bench/` is in the diff
(`git diff --name-only` over the range lists only the two markdown files). Read-only review against
PLAN-plan-qwen4-ep.md and REPORT-plan-qwen4-ep.md; no code edited; no GPU touched; no test module run
(the plan names none - see "Tests" below).

## Plan coverage - all four parts present, each with file:line

1. **Part 1 (how the QFN decode step runs a layer today across the split)** - DESIGN §1. Covers the
   stages (`GpuStage` generate.cpp:1944-1968, `SplitDrive` :1696-1706, the chained verifiers :12287,
   `set_stage` verify.hpp:202-205), one window layer by layer (`Verifier::run` verify.cpp:3658 with its
   five steps), who computes each routed pick (the `kind` table, expert_source.cpp:5603, and `kind == 2`
   at :5683 -> `PeerExperts::launch` peer_experts.cpp:248), the cross-card hand-off and its per-token
   cost (verify.hpp:223 -> 40.0 KiB per token per boundary; serial vs `SAGUARO_SPLIT_OVERLAP` at
   verify.cpp:4005 / :1510 / :3466-3469), MTP verify windows (generate.cpp:27963, T 1..4 on the shipped
   config) and batched chats (verify.hpp:246-268). The plan's "where the per-token cross-card hand-off
   happens" is answered explicitly (§1.4) with the honest conclusion that the payload is ~1 % of the
   token budget and the syncs/launches are the cost. ✓
2. **Part 2 (how DS4's EP works)** - DESIGN §2. Placement (`ep_reserve` ds4_model.cu:18265-18345, the
   refusals at :18276-18285, the pool out of the owner's own room :18328-18337, `ep_select`
   :18348-18385, `ep_select_pool` ds4_ep.hpp:66-76), the exchange (the three host-mapped buffers
   :18389-18440, `kEpTag` ds4_kernels.cuh:427-429, `helper_take_kernel` ds4_kernels.cu:3605-3638,
   `win_experts` into `ep_res`, `signal_seq` :18496, `ep_add` ds4_kernels.cu:3586-3592 called at
   ds4_model.cu:28229-28230), the scheduling (`ep_window` :18516-18528 called at :25449/:28805,
   `ep_loop` :18499-18514, `ep_release` :18532-18550 at :25457/:25461/:28812), and the per-token cost
   table (two host round trips per split layer per window, `2*T*dim*4` bytes of x). §2.5 then does the
   key analytical work: DS4's +92 % moved work *off a CPU lane onto a GPU*; Qwen4 on 4x T4 has every
   expert in VRAM (docs/MODELS.md:421), so there is no lane to move off and a Qwen4 EP pays PCIe for
   work moved between GPUs. ✓
3. **Part 3 (the options)** - DESIGN §3. All four options (a) EP 4-way (§3.1), (b) pair EP like DS4
   (§3.2), (c) TP of the dense (§3.3), (d) the hybrid (§3.4), each with its per-token exchange size
   (the table at §3.1: 960 KiB partial / 1.88 MiB rows per 40-layer window; §3.2: 320 KiB; §3.3:
   1.88 MiB), sync points (80 per window for (a)/(c)), P2P vs host paths on mangonel's topology
   (ref/TOPOLOGY.md:23-27 - QPI cannot route P2P TLPs, so 2 of a 4-ring's 4 hops are host memory),
   VRAM/expert-room effect (§3.1: a re-partition of the fixed room, 5.69 GB a card, balancing the
   11/11/11/7 split for free), MTP-verify and multi-chat behaviour (syncs per layer per window,
   amortised by T and S), and tok/s estimates against 92 under both readings of §3.0 (§3.5). The
   geometry inputs are the plan's (n_embd 2048, 256 experts top 8, 40 layers + MTP -
   geometry.hpp:86-105). ✓
4. **Part 4 (recommendation etc.)** - DESIGN §4. Recommendation: measure first (§5 gates everything),
   then build (a) only if the profile says experts are >= ~30 % of the window; (b) rejected with
   reasons (worse on bytes than (a), duplicates dense work on 70 W-capped cards, ref/TOPOLOGY.md:4-5);
   (c)/(d) a separate job. Switch name `SAGUARO_QFN_EP` with companions, registration through
   `tools/gen_env_switch_table.py` (DESIGN:621-626) - and the prefix choice is argued against the
   tree's own precedent (docs/SETTINGS.md:2352-2403). Exactness: §4.3 shows the rows form keeps the
   window bit-exact via the existing peer path's bit-identical rows (peer_experts.hpp:11-12) and
   `moe_combine_parts` (layer.cpp:567-578), where DS4's partial-sum form does not - verified against
   both sources. HIP/Metal/2x P40: §4.4 covers all three, including the #16 reporter's box
   (docs/BENCHMARKS.md:40, no P2P) and the sm_61 kernels-first order (ref/DESIGN-per-arch-kernels.md:
   48-50, :64-65). Implementation steps: §4.5, eight, each a commit with refusal-gates in DS4's shape. ✓

Plus §5 (the four measurements that gate the job) and §6 (six open questions) - beyond the plan's ask
and the right call, since §3.0's bandwidth-bound-vs-overhead-bound unknown genuinely decides whether
any of §3 is worth building.

## Verification performed (this review)

**Citations.** ~70 of the document's file:line references were read against the files, including every
load-bearing one:

- generate.cpp:4469-4474 (the `--peer-device` + `--layer-split` refusal - quoted verbatim in DESIGN
  §1.3 and the match is exact), :3617 (parse), :4022-4074 (validation, "K is the FIRST LAYER" at
  :4064-4068), :1944-1968, :1696-1706, :1766-1785, :12069-12071 (`SAGUARO_P2P_HANDOFF`),
  :12085-12110 (`p2p_handoff`), :12128-12139 (`SAGUARO_SPLIT_OVERLAP`, "measured on 2x RX 7900 XTX
  only"), :12140-12152 (hand buffers), :12174-12182 (DMTP's peer gate), :12231-12243 (`set_stage` +
  `set_handoff_rows`), :12287-12293 (chain + "one hand-off per window"), :12372 (`mtp.bind` to the
  last stage), :27963-27970 (T and `--spec-min-p`).
- verify.hpp:198-205 (the bit-exact hand-off property, quoted), :207, :223 (`handoff_floats`),
  :246-268 (batch windows); verify.cpp:1165 (`SAGUARO_VERIFY_PROFILE`), :675-678 (the stamp names -
  all 24 match the array), :1506-1513, :1510 (`wait_handoff`), :2807-2817 (hand-off write +
  `handoff_publish`), :3466-3469 (`chain_overlap`), :3658, :3693-3704, :3814-3817 (prelaunch thread),
  :3920-3925 (pool callback), :3966-3977, :4005 (the serial sync), :4026-4029, :4030-4065, :5225,
  :5257.
- expert_source.cpp:5537, :5603 (the `kind` array), :5683 (`kd = 2` at the peer test);
  peer_experts.cpp:248-338, :300-312 (`SAGUARO_PEER_DIRECT`), :306 ("only native packs"), :316-337;
  peer_experts.hpp:1-17 (quoted at §1.3/§4.3 - the quote is verbatim), :69-73 (`adapt`);
  layer.cpp:567-578 (`moe_combine_parts`); geometry.hpp:50 (`hc = 4`), :86-105
  (`qwen4_35b_a3b()`: n_embd 2048, 40 layers, 256 experts top 8, n_ff = n_ff_shexp = 512);
  verify_kernels.hpp:22 (`kVerifyMaxT = 8`), :29 (`kVerifyWideMaxT = 64`, gated by `burst_wide_on()`
  at verify.cpp:866 - the DESIGN's "64 with SAGUARO_BURST_WIDE" claim checks out).
- DS4: ds4_ep.hpp:17-21 (`ep_share_ok` 0.05..0.95), :27-54 (`ep_parse_pairs`), :66-76
  (`ep_select_pool` - the greedy "one too big does not stop the scan" is in the code); ds4_model.cu:
  2131-2133 (the one-sentence description's source comment), :5845 (`ep_reserve` at load),
  :3350-3360 (`hmap` with the `cudaHostAllocMapped | cudaHostAllocPortable` fallback), :18263
  (`ep_layer`), :18389-18440 (`ep_open`: the three buffers, the streams, the `kEpTag` tagging and the
  owner's-VRAM check at :18420-18427), :18443-18496 (`ep_enqueue` -> take -> grouped/token path ->
  `signal_seq` "always"), :18499-18514 (`ep_loop`), :18516-18528 (`ep_window`), :18532-18550
  (`ep_release`, the 2 s wait), :18555 (`ep_watch`), :18594+ (`ep_check`), :19010-19022 (the 16384-
  request INFO line), :25449/:25457/:25461/:28805/:28812 (call sites), :28229-28230 (`ep_add` call);
  ds4_kernels.cuh:22-23 (`kWin` 16, `kPicks` 8), :398 (`kRing` 64), :401-413 (`Req`), :427-429
  (`kEpTag`); ds4_kernels.cu:3586-3592 (`ep_add_kernel`), :3605-3638 (`helper_take_kernel` - the
  spin-on-seq, `__threadfence_system`, host-mapped reads and the ack are all there as described).
- Docs/history: CHANGELOG.md:575-577 (DS4 EP 12->23 / 15.7->26.4 / 16.9->31 / 32K ~5 % slower -
  verbatim), :701-703 (92 tok/s, clocks locked); docs/BENCHMARKS.md:38 (97.9, "1 / 2 / 4 at once
  57.2 / 58.9 / 68.7 total", "every expert in VRAM"), :39 (P40 Q8_0), :40 (the #10 reporter's box,
  "no P2P", GPU0 on x8); docs/MODELS.md:405 (~5.7 bits for UD-Q4_K_XL), :415-423 (the fit table -
  the 4x T4 column says VRAM for UD-Q4_K_XL), :461-466 (MTP blk.40, `--spec 3 --spec-min-p 0.5`);
  docs/TUNING.md:79 (11,22,33), :81-85 (92 tok/s, ~89 % accepted); docs/SETTINGS.md:1053-1056 (the
  DS4 EP switch rows), :1593 (BAR1 >= 1 GiB, the 256 MiB-window hang, the RX 7900 XTX #809 precedent),
  :1595 (`SAGUARO_DS4_PEER_VMM`), :1552-1571 (the DS4 TP switches), :2352-2403 (the `SAGUARO_QFN_`
  prefix precedent); ref/TOPOLOGY.md:3-5 (70 W), :23-27 (QPI cannot route P2P TLPs; ring crosses QPI
  twice), :52-55 (two models on disjoint pairs, "Not shipped"); ref/DESIGN-per-arch-kernels.md:12-17
  (the arch tables - T4 320 GB/s at :14, sm_61 dp4a/no-FP16 at :12, gfx12 sdot4/WMMA at :17), :44
  (GDN FP32 everywhere), :48-50 (sm_61 staged family), :56-57 (admission bar), :64-65 (P40 ~64 vs
  ~190 roofline); tools/test_setup_qwen4.py:269 ("11,22,33" + "the head on the last card");
  engines/qfn/src/prefill/tap_split_test.cpp:18-19 (the pinned cut); tools/qwen4/models.json:267
  (24,719,106,144) and :75 (11,520,258,240) - the pack sizes §3.0 quotes.
- The report's five corrected citations (REPORT:96-99) were each re-checked at their corrected values:
  geometry.hpp:50, verify.cpp:4005, verify.cpp:3814-3817, expert_source.cpp:5603, ds4_model.cu:18555,
  plus MODELS.md:461-466 and TUNING.md:84-85. All correct.

**Arithmetic** (recomputed independently):

- §3.0: 3 x 2048 x 512 = 3,145,728 params/expert; 40 x 256 x that = 32.21 B; 24.72 GB x 8 / 35 B =
  5.65 bpw; blob 2.22 MB; all experts 22.75 GB; non-expert 1.88 GB. Per-token table: routed 8/256 x
  22.75 GB x 40/40 ... = 710 MB (31 %), shared 89 MB (4 %), head 248320 x 2048 x 5.65/8 = 359 MB
  (15 %), dense ~1.16 GB (50 %), total 2.32 GB. All check.
- §1.4: 4 x 2048 + 2048 + 4 = 10,244 floats = 40,976 B = 40.0 KiB; 3 boundaries = 120 KiB/token;
  92 tok/s -> 10.87 ms; 2.32 GB / 10.87 ms = 213 GB/s = 67 % of 320. 97.9 -> 10.21 ms -> 227 GB/s =
  71 %. All check.
- §3.1/§3.2/§3.3 exchange sizes: 3 x 8 KiB x 40 = 960 KiB (partial); 3 x 16 KiB x 40 = 1.88 MiB
  (rows, ~2 picks/card/token x 2048 x 4 B); ring 1.5 x 8 KiB x 40 = 480 KiB; pair 2 x (1/2) x 8 KiB x
  20 x 2 = 320 KiB/token... (the document's 8 KiB/card/layer and 320 KiB/token follow); TP 1.5 x 32
  KiB x 40 = 1.88 MiB. All consistent.
- §3.5: (a) 0.66 + 0.34/4 = 0.745; 0.745 x 10.87 + 0.55 = 8.65 ms -> 116 tok/s (+26 %); Y=3: 0.745 x
  32.6 + 0.55 = 24.84 -> 121 (+31 %). (b) 2 x (0.33 + 0.17/2) = 0.83; 9.27 ms -> 108 (+17 %); 27.26
  -> 110 (+20 %). (d) 0.250 x 10.87 + 1.03 = 3.75 -> 267 (+190 %); 9.18 -> 327 (+255 %). All reproduce
  (one drift under INFO-1).
- §3.1's VRAM figures: 22.75/4 = 5.69 GB a card; 11 x 256 x 2.22 MB = 6.25 GB on cards 0-2; 7 x 256 x
  2.22 MB = 3.98 GB on card 3. Check.

**Report claims.** The commit table (REPORT:184-188) matches `git log` exactly (the five hashes, the
order). "git status is clean apart from these two" - true now and at the range's head. "scratch/ is
empty" - true. "serve/qfn_engine.py was not touched" - true (not in the diff); the report's note that
§4.2 originally cited a non-existent generator path and the review pass corrected it to the tree's real
one (`tools/gen_env_switch_table.py` writing `serve/env_switches.py`, the `--check` +
`test_legacy_env_warn.py` pair) matches what the tree carries. The "inferences, not measurements"
disclosures (T4 BAR1 at §3.1/§6.4; the BENCHMARKS.md:38 concurrency row at §1.7/§6.3) are marked in
the document itself where they are used. The report's own two extra open questions (§3.0's derived
expert/dense ratio; the 70 W cap) are legitimate and routed to §5.

## Findings

### NIT-1 - DESIGN-qwen4-ep.md:10 pairs "320 GB/s" with ref/TOPOLOGY.md:3, which does not carry that number

DESIGN:10 reads "decode uses one card's 320 GB/s (ref/TOPOLOGY.md:3, ref/DESIGN-per-arch-kernels.md:
14)". ref/TOPOLOGY.md:3 is the power line ("Cards self-limit around 70 W ..."); the 320 GB/s figure is
in ref/DESIGN-per-arch-kernels.md:14 alone (the sm_75 table row "320 GB/s (T4)"). The claim itself is
right and the correct source is among the two cited, so this is a weak-pairing nit, not a wrong
citation - but a reader checking TOPOLOGY.md:3 for the bandwidth finds the power cap instead. (The
same pairing appears at DESIGN:749-750, where TOPOLOGY.md:4-5 is cited for the 70 W cap *and* the
joules/token point - there the pairing is correct; only the :10 instance mismatches.) One-word fix
when the document is next touched; not worth a commit of its own.

### INFO-1 - §3.5's table, option (c): the two window times drift ~0.5-1 % from a strict recomputation

(c)'s Y=1 window is printed 6.56 ms; 0.505 x 10.87 + 1.03 = 6.52 ms. Y=3: printed 17.62; 0.505 x
32.6 + 1.03 = 17.49. The tok/s columns (152/170) are consistent with the printed window times, and
options (a), (b), (d) reproduce exactly, so this looks like a rounding path taken inside (c)'s two
cells only. Inside an estimates table whose whole point (§3.0, §3.5's caveats) is that the numbers
are conditional, a sub-1 % drift changes nothing - recorded so the follow-up job does not mistake the
printed cells for more precise than they are.

### INFO-2 - §3.3's "30 of the 40 layers are GDN" cites geometry.hpp:90-93, which shows the GDN config, not the count

The cited lines are the `ssm_*` fields inside `qwen4_35b_a3b()`; the count is derived at
geometry.hpp:80-82 (`n_qsa_layers() = n_layers / qsa_interval` = 40/4 = 10 QSA, so 30 GDN - the
default geometry's "GDN (36 layers)" comment at :31 is for the 48-layer default, not Qwen4). The
claim is correct for Qwen4; only the pinpoint is indirect. Same for the indexer figures at
geometry.hpp:96-97: `idx_q_heads`/`idx_key_dim` are there, `idx_top_k = 2048` is the struct default
(:47), which `qwen4_35b_a3b()` does not override.

### INFO-3 - the design's two self-declared inferences are the right ones to flag, and §5 does cover them

The T4 BAR1 = 256 MiB figure (DESIGN §3.1, inferred from docs/SETTINGS.md:1593's no-ReBAR note about
another vendor's card) and the reading of BENCHMARKS.md:38's concurrency row (§1.7) are both marked
as inferences in the document and routed to §6's open questions 3 and 4, with §5.1 the measurement
that settles the load-bearing one. This is the document's strongest honesty feature and is recorded
here so the manager knows the two places where the estimates rest on inference rather than record -
both are already named in REPORT's "Open questions" 3, 4, 7, 8.

## The brief's checklist, item by item

- **Correctness bugs**: no code in the diff, so none possible in the tree. The design's own reasoning
  was checked where it makes a falsifiable claim: the refusal at generate.cpp:4469-4474 is quoted
  verbatim and matches; the bit-exactness argument (§4.3) rests on peer_experts.hpp:11-12 +
  layer.cpp:567-578, both read and matching; the "DS4's +92 % does not transfer" argument rests on
  docs/MODELS.md:421's VRAM column, read and matching. No reasoning error found.
- **Feature-OFF byte-identity**: N/A - no switch, no code (PLAN:7 "no code"; the design adds no
  switch, DESIGN:3-4 says so and the diff confirms).
- **Locks / threads / stdout interleaving**: N/A - no code. (The design's follow-up steps correctly
  inherit DS4's sync shapes - the `ep_mu` critical section at ds4_model.cu:18520-18527, the in-graph
  waits instead of host spins at DESIGN §4.5 step 4 - which is the right place for that conversation.)
- **Generated file**: `serve/qfn_engine.py` is not in the diff and the design does not touch it
  (DESIGN:625-626 says the mode is engine-side and the server only passes the environment through -
  consistent with the tree). The future switch's registration is routed through
  `tools/gen_env_switch_table.py` + `--check` + `tools/test_repeatable_switches.py` (DESIGN:621-624),
  i.e. generator-only, as the rule requires.
- **Tests that really exercise the change**: the plan names no test module (it is a design job), so
  none were run here and none are owed for this diff - the report says exactly this (REPORT:87-90)
  and routes the test work to follow-up step 7 (DESIGN:722-725: the re-partition and exchange sizing
  as pure CPU functions in the `ds4_ep.hpp` + `tests/ds4_ep_test.cpp` shape, which exists and was read
  at the paths cited). No test-claim in either file needed re-running.
- **No paths outside the repo**: every path cited in both files is in-repo (verified by reading each
  cited file). No `/tmp`, no `/opt`, no other worktree. The report's process notes (REPORT:170-178)
  match: one `cd engines/qfn` inside the worktree, undone; nothing outside read.
- **No secrets**: neither file carries a key, token, credential or host/person name beyond the public
  issue references the docs already carry.

## GPU tests owed to the manager

None run here (none owed for a documentation diff; no GPU touched - no build, no engine, no
`nvidia-smi`). The design's own card list, re-listed so the manager can route it (DESIGN §5, §4.5
step 8; REPORT:110-137):

1. `SAGUARO_VERIFY_PROFILE=1`, one chat with drafting + 4 chats at once, shipped config
   (`--layer-split 11,22,33`, UD-Q4_K_XL, clocks locked, `--spec 3 --spec-min-p 0.5`) - reads off the
   expert/attention/host-wait shares. **This gates the whole job** (§3.0's unknown).
2. The same with `SAGUARO_SPLIT_OVERLAP=1`, and with `SAGUARO_P2P_HANDOFF=1`, each alone - neither
   measured on a T4 (generate.cpp:12128-12130).
3. Control: the same model on two cards of one pair vs the four-card 92 (docs/BENCHMARKS.md:38 vs
   CHANGELOG.md:701) - if 97.9 reproduces, "use two cards" beats every §3.5 option.
4. Clocks + power draw with one card working against four (the 70 W cap question, ref/TOPOLOGY.md:4-5).
5. (Only if 1 says build) Mangonel 4x T4, `SAGUARO_QFN_EP` on vs off: one chat with drafting, 4 chats,
   a long read; clocks locked; the KL witness against the unsplit run.
6. The 2x P40 box, same A/B - and there the sm_61 staged expert-kernel family first
   (ref/DESIGN-per-arch-kernels.md:48-50), EP after.
7. A parity witness that the EP'd window's logits equal the unsplit run's (§4.3's rows-not-partials
   claim) - on a card, since it is about kernel bit-identity across cards.

Plus the two cheap non-card facts §6 asks for: `lspci -s <bus> -v` for the T4 BAR1 (open question 4)
and one sentence from whoever ran BENCHMARKS.md:38's harness (open question 3).

## Process notes for this review

Read-only: no code file edited, nothing committed except this REVIEW-RESULT.md (force-added past the
shared info/exclude that names it, the house way). Relative paths only; no `cd` out of the worktree;
no `git stash`; no `pkill -f`/`pgrep -f`; no sub-agents; no GPU; no test module run (the plan names
none). No question asked - unattended throughout.