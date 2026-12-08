# REPORT-up-maya-1207 — upstream intake survey: mw00/project-maya

REPORT ONLY, per PLAN-up-maya-1207.md: no code changes, no builds, no GPU runs, nothing run on any card.
Every speed/capacity figure below is upstream's own measurement on upstream's hardware, quoted as evidence —
none of it is measured on our fleet. Working data (not committed): `scratch/new-full.txt` (the 453 commits),
`scratch/groups.txt` (area grouping), `scratch/prs-new.txt` / `scratch/prs-old.txt` / `scratch/maya-prs-full.txt`
(the 224 open PRs), `scratch/ported2.txt` (the 83 upstream hashes our port commits cite).

## 0. Summary

Since our last wholesale intake (upstream **v1.1.90** = `aad6b12c5`, 2026-12-02 — not v1.1.78 as the plan says;
see §1) upstream added **453 commits** and carries **224 open PRs** (158 new/updated since the 11-24 triage,
66 unchanged). The single biggest area — the `maya-qwen4moe` engine, 211 commits — is under the **Project Maya
Attribution License 1.0**, so it is IDEA-only for us (§2). Of the rest: ~30 items are ALREADY-HAVE (verified in
our tree, §7), a handful are NOT-APPLICABLE (their arch: P100/MI200/Arc/NVLink/multi-AMD/helper-GPU/Windows/
AVX-512), and the actionable remainder is ranked below. Five items new since 11-24 make the top ten:
DS4_LAYER_YIELD (#1390, concurrent-serving TTFT -90%), Ling top-k (#1521, exact, +18% sampled decode),
HY4_LEND (#1432, +34/63% decode on sm_75 cards in exactly our Hy4 shape), the GLM hc3 deadlock fix (#1545, a
hang on our DFlash2 config), and DS4 decode graphs (#1590). Five 11-24 carry-overs hold slots (#960, #630,
#1045, #1166, #941): #960 is promoted from runner-up into slot 5 when #1231 is discharged as ALREADY-HAVE —
upstream merged the fused DSA indexer (`5ad020ece`) on 11-29, before this survey's base, and our tree has
carried it since the u90 intake, gated sm_80+/non-ROCm and inert on our fleet (§7); two 11-24 items are
re-graded down with reasons (§4).

## 1. Scope, inputs, method — deviations from the plan

- **The plan's input files are not in the worktree** (`plans/q1/upstream-1207/*.txt` — `plans/` does not exist
  here; `ref/` holds only glm.py/ling.py/load.py/upstream-llama.cpp). Inputs were reconstructed from the
  worktree's own `origin` (mw00/project-maya, full history) and `gh` (authenticated): `git log
  aad6b12c5..origin/main` = 453 commits; `gh pr list --state open` = 224 PRs with created/updated dates.
  If the canonical plan lists differ, re-run the classification against them (open question Q2).
- **The plan's sync point is stale.** It says "our last sync is upstream v1.1.78"; git says the last wholesale
  intake is **v1.1.90** (`aad6b12c5`, merged via `51805f779` / `7d1742ce2` "Merge u90"), and `docs/UPSTREAM.md`
  records the 2026-12-05 policy change: Saguaro forks at 1.4.0 with **per-release triage** from now on. The
  survey base is therefore `aad6b12c5..origin/main` (453 commits, release prefixes `v1.1.91:` … `v1.2.5:`;
  upstream's own v1.2.x tags collide with ours and were not used as boundaries).
- **PR-number matching is unreliable**: our issue numbers collide with upstream PR numbers (e.g. our "#1474" is
  the Q2_0 HIP signed-zero fix; upstream PR #1474 is the GLM role stop). Ground truth for ALREADY-HAVE is the
  83 upstream hashes cited by our port commits (`scratch/ported2.txt`) plus direct tree greps; every MARK below
  carries a file:line or a port-commit id (§7).
- **The 66 PRs unchanged since 11-24** keep their `docs/triage/TRIAGE-upstream-prs-20261124.md` verdicts and are
  not re-litigated here (plan: "do not repeat what it already classified"). This report re-grades only items
  whose evidence changed or that the earlier triage mis-filed (§4).
- Hardware weighting per the plan: T4 sm_75, P40 sm_61, RX 9070 XT gfx1201 (HIP), Mac Metal M2; first-class:
  exact results, speed, AMD = CUDA. Host CPUs have AVX but **no AVX2** (every AVX-512/AVX2 kernel PR is N/A).
  No NVLink/P2P on T4/P40; no second AMD card; no mixed NVIDIA+AMD PC (both flagged as verify-items, Q7/Q8).

## 2. License (checked per file, per the plan)

- **Main tree** (`src/`, `include/`, `serve/`, `tools/`, `docs/`): MIT — portable with NOTICE credit. All PORT
  candidates below live here.
- **qwen4moe** (the upstream engine; on `origin/main` it lives at `src/qwen4moe/`, with `docs/qwen4moe/` and
  `tests/qwen4moe/` — an earlier draft's path `engines/qwen4moe` never existed there; the whole 211-commit
  area, releases v1.2.0-v1.2.5, plus its 13 open PRs): **"Project Maya Attribution License 1.0"** (`docs/qwen4moe/LICENSE`, introduced by
  `4aee8fed7` "the engine's own licence …, --licence, contributor terms"). It requires prominent attribution in
  README/website/About/`--version`/release notes and carries contributor terms — code porting would drag those
  obligations into our tree. **Verdict: IDEA-only. No code from the qwen4moe engine is ported.** This blocks the
  largest single area upstream has added since our base. Our QFN already serves Qwen4-35B-A3B (97.9 tok/s 2x T4,
  108.6 9070 XT with drafting, 70.0 P40, 62.0 Mac), so the ideas feed QFN, not a new engine (§5, §6).
- **External PR authors** (Maxrio9, yeze, vdkcf, pepuscz, cobra91, oscarlius, meteorite6, …): upstream's
  contributor terms cover merged code; unmerged PRs ported under the house procedure (merge, resolve,
  `tools/saguaro/rename_upstream.py`, cite "(upstream <hash>, ported)").

## 3. Top 10 PORT candidates, ranked by expected value for us

Effort = rough agent-hours for port + rename layer + CPU tests (S 1-3h, M 4-10h, L 12-24h); GPU A/B batches are
the manager's (§8). "Exact" = same tokens by construction or by upstream's verification.

| # | Item | From | What it gives us (their numbers) | Our fit | Exact? | Effort | Risk |
|---|------|------|----------------------------------|---------|--------|--------|------|
| 1 | **#1390** DS4_LAYER_YIELD (1 commit) | new | a long prompt's read pauses between layers for running answers: ttft_median 4.62→0.47 s (-90%), p90 -26%, output +8.5% beside answers (7900 XTX, --parallel 3) | DS4 --parallel + dspark on 4x T4 and 9070 XT | yes (bits kept; read takes longer) | S-M | low-med |
| 2 | **#1521** Ling sampler top-k in one pass (1 commit) | new | sampled decode +18% (7900 XTX); identical distribution and tokens, verified in 10,800 host cases | Ling sampled on 9070 XT / 4x T4 / P40 | yes | XS-S | low |
| 3 | **#1432** HY4_LEND | new | idle prompt arena lends its room to routed experts between prompts: decode +34% / +63% on 2x Quadro RTX 5000 (sm_75), Hy4 Maya-S IQ2_S, 13% of experts in VRAM | 4x T4 Hy4 = the same shape (most experts on the CPU lane) | yes by default (residency, not math — verify) | M | med |
| 4 | **#1545** GLM hc3 cooperative-launch deadlock fix | new | kills the hc3 grid-barrier deadlock (29/32 blocks resident on the drafter card) → permanent 100% spin + host hang in draft_finish; fixes #1447 | GLM DFlash2 ON is our config (4x T4 + Mac CUDA side); hc3_kernel/grid_barrier are ours (src/kernels/cuda/glm_fast.cu) | correctness fix (same intended tokens) | M | med |
| 5 | **#960** GLM keep-paid-experts: DEMOTE/ADMIT=all (11-24 TAKE) | carry | every expert the tiers already paid for is kept, so a spilled GLM-5.3 reads less from the SSD: decode +21%, the same bits | GLM spilled decode on 4x T4 / 9070 XT; unported — no `GLM_DEMOTE` in our tree; small host-side change | yes (same bits) | S-M | low-med |
| 6 | **#630** GLM route-in-one-pass (11-24 TAKE #2) | carry | decode route in one pass: 3 block barriers not 9 (ROUTE_ONE): route -24%, decode -0.35%, bit-exact on every GLM card | all GLM cards | yes | S-M | med |
| 7 | **#1045** DS4 RAM store: per-expert size-class slots (11-24 TAKE #5) | carry | +24% experts in the same RAM (11,700 vs 9,430 in 114 GB), decode +10%, prompt +12%, answers unchanged | DS4 --ssd-cache **iff our deployments use it** (Q3); 4x T4 (256 GB) and 9070 XT (96 GB) both stream | yes | M | med |
| 8 | **#1166** GLM prompt-lookup drafts (MAYA_GLM_LOOKUP, 11-24 TAKE #8) | carry | suffix-index drafts beside DFlash2's 7-token block, up to 15 slots; agent text repeats itself; big agent-decode win | GLM DFlash2 on 4x T4; the suffix drafter is already in our tree (src/mm3/mm3_main.cpp, src/program/generate.cpp) | yes (all drafts verified) | M | med |
| 9 | **#1590** DS4 decode windows as CUDA graphs (opt-in) | new | one cudaGraphLaunch where there were ~1,600 per window; default path bit-identical; covers threads form (--tp/--threads) and the DSpark drafter's windows | busy T4 boxes (serve + agents share the host); DS4 tp + dspark | yes by default | M-L | med-high |
| 10 | **#941** Metal: preserve prompt state on interrupted requests (11-24 TAKE) | carry | verified matching prefix kept on PAUSE + optional process-local SSD snapshot slots: M2 Ultra reused 60,312/60,313 tokens vs ~103k reread; KL=0 at 1,415/12,015 | GLM Metal on M2 Max; serve has PAUSE; new files slot_state/slot_index/slot_metal/glm_prefix_snapshot + tests | yes (prefix validated) | L | med-high (macOS-only testing) |

Notes per item:

1. **#1390** — one commit, opt-in (`MAYA_DS4_LAYER_YIELD=1`, `_MS=100`), closes their #930, works with
   DS4_BORROW. The yield costs read time (7-17% alone, 33% for 8K+ under agent_bench) — a latency-vs-throughput
   trade we can tune per machine. First pick because concurrent-serving TTFT is our worst observed axis.
2. **#1521** — the cheapest exact win in the set: one commit in `src/ling/ling_main.cu`, which upstream has not
   touched since v1.1.91; our file has diverged (elastic KV, drafting fixes) so it is a manual port, but the
   change is one function (`build_target_dist`). No `top_k` or T=0 → nothing changes.
3. **#1432** — measured on sm_75 16 GB cards with the CPU lane carrying most experts: our 4x T4 Hy4 row. The
   lend family overlaps: #1311 (`--lend`) and #1317 (`HY4_ARENA_LEND`) are earlier iterations — take **#1432**
   only (it has the measurements). Interaction to check: our Hy4 configs' `--chunk` sizing (a smaller chunk
   decodes faster precisely because less VRAM is held for prompts — the lend removes that pressure).
4. **#1545** — a hang is worse than slow: the deadlock pins a card at 100% util and wedges the host in
   `draft_finish → cudaStreamSynchronize`. Cooperative launch (`cudaLaunchCooperativeKernel`) guarantees
   co-residency; check occupancy on T4 (2x T4 TP GLM runs the drafter beside decode) and remember Mac Metal is
    unaffected (CUDA-only path). Pair with #1474 (role stop — merged upstream in-range; port from the merged
    commits, not a PR diff) as one GLM correctness batch.
5. **#960** — carry-over (11-24 TAKE), promoted from runner-up when **#1231** was discharged as ALREADY-HAVE:
   upstream merged the fused DSA indexer (`5ad020ece`, 11-29) before this survey's base and our tree has
   carried it since the u90 intake — wired, `SAGUARO_GLM_DSA_INDEXER` default-ON, but gated sm_80+/non-ROCm,
   hence inert on our whole fleet (§7). If the long-context gain is still wanted on sm_75, the indexer needs a
   new retarget (its kernels are sm_80+ cp.async/mma based) — new kernel work with its own measurement plan,
   LATER rather than a top-10 port.
6. **#630** — carry-over, bit-exact on every GLM card, small host-side change; depends only on already-merged
   upstream work. Do in the same GLM batch as #960.
7. **#1045** — carry-over. **Conditional on Q3** (do our DS4 deployments run `--ssd-cache`? repo configs are
   deployment-generated; `serve/` shows no ssd-cache key). If yes, this is arguably #3: +24% cache capacity on
   exactly the machines that stream experts. Replaces the two older store PRs (#897/#963, superseded per 11-24).
8. **#1166** — carry-over. Opt-in; drafts are all verified, so answers are unchanged. Needs the suffix index
   over the prompt (infrastructure exists in-tree for MM3/QFN) wired into the GLM verify window's 15 draft slots.
9. **#1590** — carry-adjacent new item; overlaps **#1548** (dodamih's multi-request graphs, 6-layer chunks) —
   take **#1590** (it covers the threads form and the drafter). Graph capture on a diverged DS4 is the risk;
   default path stays bit-identical, so an A/B gate is clean.
10. **#941** — the only Mac-item; large (new state serialization + serve.cpp + engine + 4 test files + a
    server pause test). The SSD-slot half is off by default and may contain conversation data — keep it off in
    our deployments, take the PAUSE-prefix half first. Manager needs a Mac batch (§8).

**Runner-up (swap-in order):** #1222 (Hy4 HY4_PSTREAM, prompt 1.3-1.8x on VRAM-short Hy4 — our
4x T4 Hy4), #1414 (MM3 chunks pipelined over the layer split, "the same logits"; our MM3 4x T4 reads one GPU at
a time — swap in for #941 if the Mac batch is deferred), #1219 (IK2 six block types, UD-IQ3_XXS on 16 GB T4),
#1024 (pinned-host 2 MB huge pages, fixes AMD compaction stalls, large), #1474 (GLM role-token stop — cheap
correctness gap: `154826` appears nowhere in our tree; pair with #1545; note upstream **merged** #1474 inside
this survey's range on 12-03 — `ee43d2617`/`99285227e`/`c85e8ae19`, opt-in `MAYA_GLM_ROLE_STOP=1` — so the port
source is those merged commits, not an open-PR diff, and the PR itself reads closed), #1580 (DS4 lane-retiming fixes, ssd-cache
conditional), #1560 (DS4 vision F32/split-MLP mmproj acceptance, XS), the DS4 knob cluster (§5), #1526 (serve:
avoid mid-session prefix rereads), #1280 (Hy4 copy drafts), #1277/#1374 (session-persistence family — pick one).

## 4. Deltas from the 11-24 triage

- **#952 (Pascal kernels) — was TAKE #4, now NOT-APPLICABLE.** The PR's kernels are gated to compute
  capability **6.0 only** ("runs only on compute capability 6.0"; the two prompt-path values apply "only when
  every GPU … is compute capability 6.0"). P100 lacks dp4a; our P40 is **sm_61 and has dp4a**, and our Pascal
  story is separate (GLM's #214-style guards, our own `ik2_pascal.cu`). The 11-24 note "matches our Pascal
  recipe (STRATA_EXPERIMENTAL_SM60)" described the approach, not applicability — we have no P100.
- **#712 (DS4 Q5_K IMMA) — was TAKE #3, now LATER.** Opt-in and bit-identical, but it only helps **Q5_K GGUF
  packs**; our measured DS4 rows are GSQ-RCO IQ2_XS and no Q5_K DS4 pack is offered (no Q5_K row in
  docs/MODELS.md or the quant tables). Re-grade if we ever offer DS4 Q5_K.
- **#1231 — discharged as ALREADY-HAVE, out of the top 10.** Upstream merged the fused DSA indexer
  (`5ad020ece`, 2026-11-29) before the survey base `aad6b12c5`, so it is not in the 453-commit range and not
  an open PR; it has been in our tree since the u90 wholesale intake — wired but gated sm_80+/non-ROCm, inert
  on our fleet (§7 ledger). Not a port; an sm_75 retarget of the indexer would be new kernel work (LATER).
- **#1045, #1166, #630, #941** — carry into the top 10 above (still open, still unported, still the best of
  their areas); **#960** is promoted from runner-up into #1231's slot. **#1222, #1219, #1024** — remain TAKE
  per 11-24; listed as runner-ups, not re-ranked against the new evidence.
- New since 11-24 that change the picture: **#1390, #1521, #1432, #1545, #1590** (all top-10), #1578 (turned out
  ALREADY-HAVE — our tree already carries the sm_70 WMMA guards), #1571/#1468 (multi-AMD — N/A, single card).

## 5. Full classification — the 453 commits (v1.1.90..origin/main), by area

Group counts from `scratch/groups.txt`. Verdicts: **MARK** = ALREADY-HAVE (ledger §7), **PORT** = §3,
**LATER** = worth a card batch later, **N/A** = not applicable (reason), **IDEA** = license-blocked or
borrow-the-technique.

### qwen4moe-engine — 211 commits — IDEA (block; license §2)
The entire `maya-qwen4moe` engine (v1.2.0 `c53bbf810` → v1.2.5 `59510d330`): CPU lane (AVX2/AVX-512
`50a4a21e4`, `9937d74f9`), GPU backends G0-G12 + HIP (`c75b1d17c`) + Intel SYCL, the v1.2.1-1.2.5 fast-kernel
waves (fused launches, WMMA/FP22/XMX, multi-token T=1..8 GEMV/attention/router), MTP + prompt-lookup drafting
(`999733ccc`), conversation state (`bc3b273d0`, `016ee08ed`), refusal ablation (`01d1453f1`, `7505121a6`),
clean-room guard work. **No code crosses the license boundary.** Ideas worth borrowing into QFN (technique
only): native EXL3 loader + FITQ (`#1596`/`#1581`), TP=2/layer-split with per-stage sessions (`#1583`), KV
streaming, zero-replay MTP verify, phase-aliased prefill scratch (`#1600`), prefill room lending (`#1584`),
slab-packed VRAM planning (`#1589`). One serve-side note: `1f4b7ed01` (fragment-storm / marker-salad guards in
the loop guard) touches `serve/` (MIT) but is Qwen4-output-specific — IDEA for our loop guard, not a port.

### ds4-deepseek — 46 commits — mixed
- MARK: `812c6aef1`/`1c39385e1` DS4_PIPE (#1467); `d51ccda49`/`a2432f94c` reader NUMA pin (#1477); `e2ac2d7b4`
  staging-copy wait (#1382); `e9553b05b` pool one-caller (#1421); `4b79313bc` early-close thinking (#1392).
- PORT (PRs, §3): #1390, #1590, #1045, #1580, #1560.
- LATER (the **exact-same-bits knob cluster**, opt-in; measured on upstream's XTX/rigs, need T4 + 9070 XT A/B):
  `2fce9a652`/`0f0b6240c` DS4_HC_MSN (needs DS4_HC_FUSE=2 — we have it), `d0702b1ed` DS4_ROUTER_ROWS=2 for the
  router pair (ROUTE_FUSE is ours), `3b43de7a5`/`933b5d082` DS4_AR_POST/DS4_LATE_POST, `7503ab6ab`/`558cf2dd2`
  DS4_ATTN_PF (HIP/XTX-tuned — re-measure on gfx1201), `dbbdc2dff`/`790a6a3ff` DS4_KV_ONE/DS4_FIN_FOLD,
  `d601b285d` DS4_ROUTE_WARP/DS4_X_EARLY/DS4_PUB_FOLD, `e4e23266a` DS4_MOE_LATE_PART, `e03420a86`
  add_part_rows. Launch-count reductions — most plausible on the launch-bound T4 boxes; one batch, one A/B.
- LATER: the EXL3 tc upgrades (`a9956f499` K2=12 rolling prefetch, `d8fdc350d`/`5263b7faf` tc gemm BM=64,
  `a6659a22a` fused rot+swiglu, `0658546d9` w16 scratch, `cc8be58e7` K=6) — EXL3 is our GLM/DS4 quant family,
  but upstream measured on sm_80+/sm_120; a T4 (sm_75) A/B is owed before any default. `cadba6927` BAR1_GB,
  `567733b52` PP-line, `e465837b1` prof-mark lock wedge (TP + PROF only — we don't run DS4_PROF in prod),
  `#1479`-line prof detail.
- N/A: `085da60bd` DSA 32/16-pool score kernel (99/117 KB smem — T4/P40 have 64 KB); `a9a2ac8de` VBMI2 CPUID
  (no AVX-512); `93e784fea` + `#1339` + the pepuscz helper cluster (`#821`-`#1034` chain, 11-24: stacked
  chains) — no lead+helper GPU shape in the fleet; `fd85515d0`/`ca3b3992b`/`f1539db44` DS4_PROF internals.
  (No Windows host passes exist in this group; an earlier draft mis-cited `f804d8d1f` here — that commit is a
  qwen4moe NVIDIA-only gate, `src/qwen4moe/gpu/q4g_backend.cu`.)

### intel-arc — 46 commits — N/A (no Intel Arc hardware)
SYCL/XMX kernels, WSL2 setup, Arc GLM/Hy4/IK2 ports. The "source pass" line-number commits follow shared-file
moves — no action owed. (If an Arc card ever joins the fleet, revisit #1519's SYCL backend shape.)

### glm — 40 commits — mixed
- MARK: `0144d856f`/`0fa3464c2`/`e960131ac`/`c30fa1da3` verify-window commit helper (#1475); `24bd728d8`
  dflash fuse + 3-part graph (#1443); `f3090dca4` row cost timed with the lane (#1500); `6c84efc66` prestage
  prop + CPU base (#1493); `7cb3a7b26` provisional routes (WIN_PROV); `2eeaf2e6c` second `</think>` (#1286);
  `d191c05e9` picture-checkpoint img hash; `436607492` markup rejection (#1412); `7b98d28fb` BatchSlot ring
  (#1441, part).
- PORT: #1545, #1166, #1474 (role-token stop — `154826` is absent from our tree; `154828` appears only in the
  snapshot-position code, generate.cpp:2350; upstream merged #1474 in-range 12-03 — `99285227e`, opt-in
  MAYA_GLM_ROLE_STOP=1 — so port from the merged commits, not a PR diff).
- LATER: `74c4d7388` answer reserve (#1476); `bf5914fa4` MULTI_HOST_SNAP; `d2f48667e` mma64 prefill attention
  (verify sm_75 WMMA relevance); `93c480431`/`0f65c1a9e` 16-slot verify scratch (#1402, VRAM cost on 16 GB T4);
  `300556a3a` WIN_KDA_FUSED (#1425); `db580c03d` small-row BF16 GEMV + hc3 Sinkhorn overlap (#1445 — BF16
  parts are sm_80+-leaning); `afc955cc5` 1-socket pinning (#1446); `16acd3300` batched-fetch gate;
  `3ae9e09be` reset-drops-snapshot fix; `827ca317a` HIP `__ldcs` guard (9070 XT GLM, unmeasured row).
- N/A: `0c3538a12` TF32/BF16 TC GEMM (sm_80+; T4/P40 have no TF32/BF16); `f2d2ac398`/`eedfb704d` AMD link mode
  (#1275 — no mixed NVIDIA+AMD PC, Q8); `10e31b6de`/`511ef388d` window route fused/global (upstream took them
  back out — nothing to un-adopt); `eddbfa092`/`35da3da15`-style README/docs rows; `cf7f30498` declaration fix.

### ik2-inkling — 39 commits — mixed
- MARK: the bl48 drafting batch (`e2981325a`, `4290624a4`, `41eba0443`, `ccbdcbb73`, `0062fec17`); `a9c98bff6`
  (#1381); `940ea6f11` (#1514); `5a7f16b4a` serve crash-vs-RAM (#1306).
- PORT-VERIFY: the multi-GPU KV-lend enablement (`d2291b3dd`, `e982d447f`, `240588093`, `3654bc369`) — we have
  SAGUARO_IK2_LEND (ik2_main.cu:5612/6484) and run IK2 TP on 2x T4; check whether lend/streaming is wired for
  the split (Q6). `1ecc6bb4b` Hy4 TP thread-safety is in the hy4 group but lands the same way.
- LATER: the **RDNA HIP kernel set** (`d5f94bc20`, `1f6789d82`, `06b3a0a81`, `03657457a`, `5b1c3395e`,
  `8e4b419ed`, `a0a5d83f5` — "the generic rows to the bit"; `bc4ddbfeb` is a read-rate test for the dense
  products, `ik2_rdna_pf_test`/IK2_RP_DENSE, not a kernel row): targets IQ1_S/IQ2_XXS/NVFP4/Q8_0
  paths; our 9070 XT IK2 row is UD-Q4_K_XL, so expert kernels mostly miss — but `a0a5d83f5` (drafter Q8_0
  products) may apply if our DSpark drafter pack is Q8_0 (Q9). The **lane-parity cluster** (`e3161035d`,
  `180ebe40c`, `a9132b27d`, `d16c7f7a1`, `9a80ef01c`, `fbec109ea` — CPU-lane sizing under load) as one batch;
  `f16e5fbb2`/`daa55ac72` checkpoints + session snapshots (#1396/#1497); `f8f20ec47` offload calibration
  (#1582); `f2667d08f` thinking-off streams; `87921685a` tier-order; `95a8c39e8` drafter rest.
- N/A: Windows pinning (`bcb7e31ca`, `ba5dfa098`, `#1528`); `#1361` Q2_0/BF16 GSQ-RCO (we serve UD-Q4_K_XL +
  Strata SQ on IK2, not GSQ-RCO); docs/version (`338aa9a73`, `ecda34a84`, `7e553367a`).

### hy4 — 15 commits — mixed
- MARK: `820a7c681`/`166e90045`/`bc9c99740`/`07bcfca48`/`683b8d9a1` (the #1310/#1312/#1316 kernel splits, bl50);
  `1e163b3cb` DFly2 AMD trap (#1384).
- PORT: #1432 HY4_LEND (§3). PORT-VERIFY: `1ecc6bb4b` (#1371, three TP thread-safety bugs — diff against our
  489-line hy4_tp.cpp); `e43fe1058` (12-07: streamed experts' copies take the lane's lock under HY4_PP — our
  SAGUARO_HY4_STREAM_PIPE exists, hy4_model.cu:8731; check whether the fix is in).
- LATER: the oscarlius TP knob cluster (`#1348`-`#1350`, `#1357`-`#1358`, `#1372`-`#1373` — verify Hy4 tp usage
  on 4x T4, Q5); `#1565` side-by-side GPU+CPU-lane prompt reads; `#1309` --prefill-pipe (compare with our
  HY4_PP); `#1307` --pin-experts; `#1280` copy drafts; `#1277` conversation slots; `556f5ac56`/`#1498` Q4_K
  draft-block sizing.
- N/A: `#1437` Hy4 link (no mixed rig); `#1311`/`#1317` (superseded by #1432 — do not double-port).

### other — 26 commits — mostly N/A / MARK
- MARK: the Maxrio9 merge commits for #1441 (part), #1443, #1493, #1382 (`1f12126ae`).
- N/A: the Ampere sm_86 wave (`1dc22b597`, `cb670a1ea`, `9ac12d4ae`, `1e3f26978` — no Ampere cards); version
  bumps (`2d9c3e5d8` and friends).
- LATER/IDEA: `35da3da15` token-usage page (observability, IDEA); `ad39d2003` (#1514 merge — MARK via ik2).

### docs-meta — 7 — N/A (versions, README rows, DGX_SPARK — hardware we do not have)

### build-win-ci — 7 — MARK / N/A
- MARK: the CMake native-arch series `7e6c155ad` + `da8a1e4be` + `213711c53` (CMakeLists.txt:228-235 carries
  the "before enable_language(CUDA)" comment verbatim).
- N/A: Windows (`53b134225`, `c718e5f6e`, `c19311d54`); `4cb70c3c5` test-build tweak.

### serve — 6 — MARK / LATER
- MARK: `c62afbd66`/`3943eb8cb` vision card selection + `"gpu": false` (#1050, bl52); `5a7f16b4a` crash-vs-RAM
  (#1306 — our crash page, server.py:905/923).
- LATER: `7ac1fffb8` (#1541) reasoning-effort words per Qwen family (QFN templates); `743a4c09c` prompt-memo
  ordering; `926cd820b`/`1e6124da2` (12-07 follow-ups to the gpu:false behavior — verify against our bl52 port);
  `2c9410106` (#1533) crash-vs-RAM second case.

### ling — 4 — MARK / LATER
- MARK: `2a3e9681d` staged experts in slots (#1398); `eab472478` --layer-split N0,N1 (ling_main.cu:2702/2762).
- LATER: `bed765ffa` RAM_HEADROOM_GB. PORT: #1521 (§3).

### gpu-kernels-generic — 3 — N/A
`9ad3df060` (#1278 two-GPU AMD helper — no such shape); `a961da257` DSA 99 KB smem (smem-gated, N/A);
`ee1ecf222` AVX-512 VBMI2 parity test (no AVX-512).

### vision — 2 — MARK (#1050, bl52)

### mm3 — 1 — LATER
`47e1ab77b` (#1556) scratch-allocation failure names the CUDA call — cheap diagnostics, port alongside #1414.
PORT: #1414 (runner-up §3).

## 6. Full classification — the 158 new/updated open PRs

The 66 unchanged PRs (`scratch/prs-old.txt`) keep their 11-24 verdicts. One line per PR; "T10" = §3 top 10.

**DS4 (62):** #1608 LATER (answer-changing residency bias; the concept is already ours in QFN —
SAGUARO_ROUTE_PRIOR/ROUTE_RESIDENT, engines/qfn/src/program/generate.cpp, pinned off in tools/test_repeatable_switches.py:65-67;
upstream's own bench non-deterministic) · #1590 **T10-9** · #1580 PORT (ssd-cache conditional) · #1578 MARK
(guards already: ds4_gguf.cu:879/1012, ds4_iq.cu:1239) · #1575 N/A (AVX-512) · #1566 LATER (TP pipelined
decode; verify tp+parallel) · #1564 LATER (ssd-cache conditional) · #1563 IDEA (subspace ablation) · #1562 N/A
(AVX-512 VNNI) · #1561 N/A (--ppl path) · #1560 PORT (vision F32 half; DS4_PROF half N/A) · #1557 LATER (NUMA) ·
#1550 LATER · #1548 N/A (superseded by #1590) · #1547 N/A (Windows) · #1544 LATER · #1543 LATER · #1532 IDEA ·
#1519 N/A (SYCL/Arc) · #1511 LATER · #1510 LATER · #1509 N/A (PROF) · #1507 LATER · #1504 LATER (NUMA) ·
#1460 LATER (verify TP2) · #1450 LATER (verify P2P; bl36 precedent needs a host-staged fallback) · #1428 MARK ·
#1400 LATER (ROCm vision staging, 9070 XT) · #1393 LATER · #1390 **T10-1** · #1386 N/A (engram tooling) ·
#1380 LATER · #1360 MARK · #1354 LATER · #1339 N/A (helper) · #1246 LATER · #1245 N/A (mixed rig) · #1243 MARK ·
#1194 LATER (11-24 near-miss: KL-check first) · #1162/#1158/#1157 N/A (NVLink) · #1141 N/A (GEN format) ·
#1119 LATER · #1045 **T10-7** · #1034/#1033/#1032/#1031/#1003/#1002/#967/#959/#904/#821 N/A (helper cluster;
11-24 stacked chains moot without a helper) · #1029 LATER · #985 LATER (abliterated conversations kept as
slots and shared starts too, taken back only with the same projection; cf. #1277 conversation slots) ·
#933 IDEA · #931 LATER/IDEA (MXFP4 pre-AVX2 — host
class matches, quant not served) · #867 MARK · #812 MARK · #712 LATER (§4).

**IK2 (18):** #1571 N/A (single AMD card) · #1537 LATER (EXL3 packs, big, NVIDIA-only) · #1528 N/A (Windows) ·
#1470/#1455/#1454/#1453 N/A (multi-GPU HIP) · #1456 LATER (MPOL_LOCAL eviction; verify CPU-lane use) · #1415
LATER (compare with our SAGUARO_IK2_TP, ik2_main.cu:439) · #1406/#1405/#1399 LATER (verify --parallel usage;
Volta sm_70 parts N/A) · #1389 N/A (2080 Ti NVLink) · #1387 LATER (answer-changing re-quant, opt-in) · #1374
LATER (session-persistence family) · #1361 N/A (GSQ-RCO not served on IK2) · #1344 LATER · #1330 IDEA (DFlash2
drafter).

**Hy4 (16):** #1565 LATER · #1437 N/A (link) · #1432 **T10-3** · #1373/#1372/#1358/#1357/#1350/#1349/#1348
LATER (TP knob cluster; verify tp usage) · #1317/#1311 N/A (superseded by #1432) · #1309 LATER (vs our HY4_PP) ·
#1307 LATER · #1280 LATER · #1277 LATER.

**GLM (5):** #1545 **T10-4** · #1166 **T10-8** · #1165 N/A (NVLink) · #1148 LATER · #1147 LATER.

**Ling (5):** #1521 **T10-2** · #1457 LATER (video input; verify Ling vision) · #1346 MARK
(SAGUARO_GLMD_MLA_DEC_RDNA, ling_kernels.cu:1990) · #1343 N/A (multi-AMD setup) · #1247 IDEA (quant tooling).

**MM3 (3):** #1414 PORT runner-up · #1534 LATER · #1535 LATER.

**serve (5):** #1529 LATER (feature exists; verify fix) · #1526 LATER · #1478 LATER · #941 **T10-10** ·
#855 IDEA.

**vision (1):** #1538 N/A (V100-only).

**quant-format (6):** #1573 LATER (verify n_ff divisibility) · #1558 N/A (AVX-512) · #1506/#1505 LATER ·
#1267 LATER (multi-file packs) · #1049 LATER/IDEA (Q5_1 named in glm_model.hpp/gguf_reader.hpp GGUF-side;
MMVQ kernel path unverified).

**qwen-other (4):** #1607/#1605 N/A (docs) · #1359 IDEA (Strata-engine 0.1.67 tool for Qwen3.8-Flash-Next —
our QFN lineage; check relevance) · #1268 LATER (Qwen UD quant formats — verify target engine; if the main-tree
loader, a possible QFN quant path).

**ci-build (2):** #1602 LATER (setup UX, S) · #1530 N/A (nvcc+clang compat; we build nvcc).

**windows (1):** #1585 N/A.

**qwen4moe (13):** all **IDEA** (license §2): #1604 multi-slot spec decode · #1600 100k prefill (2,412 tok/s) ·
#1596 EXL3/TP2/KV streaming (142-213 tok/s MTP, 5,025 PP) · #1594/#1587 QSA scratch alignment · #1593 host CPU
lane for RAM tiers · #1592 separate-file MTP drafter · #1591 BF16 MoE kernels · #1589 slab-packed VRAM plan ·
#1584 prefill room lending · #1583 per-stage sessions · #1581 FITQ/EXL3/EP/TP2 · #1577 batch CUDA prefill
experts.

**other (17):** #1508 LATER (ix_src indexer chain; T4's 64 KB smem cannot host the 99/117 KB score kernels —
verify relevance) · #1501 LATER/note (our iq_avx1.cpp already covers IQ2_XXS/XS/S, IQ3_XXS/S, Q5_K, IQ4_XS for
GLM+DS4 lane+hy4 — DIVERGENCE GLM #3; their Q4_K row is the one gap) · #1468 N/A (multi-HIP pool) · #1449 N/A
(MI200) · #1420/#1419/#1418 LATER (DS4 parallel draft/launch cluster; verify --parallel) · #1417 MARK · #1413
MARK (glm_dense_mv.cuh:3; note upstream gates it sm_80+, so it is inert on T4/P40 as ported) · #1318 LATER ·
#1284 IDEA (GLM control vectors — not served) · #1279/#1258 LATER · #1266 IDEA (PLE format, qwen4moe loader) ·
#1145 LATER (11-24 near-miss, hash-exact both engines) · #1142 LATER (loop-guard memo; our loop guard exists) ·
#952 N/A (§4).

## 7. ALREADY-HAVE ledger (MARK items verified in this survey)

| Upstream item | Our pointer |
|---|---|
| #1467/`1c39385e1` DS4 pipelined decode | `src/ds4/ds4_main.cpp:2567` (SAGUARO_DS4_PIPE) |
| `d51ccda49`/ #1477 reader NUMA pin | `src/ds4/ds4_model.cu:47,5736` (SAGUARO_DS4_READER_PIN, on by default) |
| #1382/`1f12126ae` staging-copy wait | pr-take-2 (per port log; `scratch/ported2.txt`) |
| #1421 pool one-caller; #1392 early-close thinking | 1.3.4 batch (CHANGELOG) |
| #812 DS4 expert-parallel relay | `src/ds4/ds4_main.cpp:99` (SAGUARO_DS4_EP) |
| #867 EXL3 lend | `src/ds4/ds4_model.cu:800,3128` (DS4_EXL3_LEND) |
| #1428 EXL3 non-temporal loads | `src/kernels/cuda/exl3.cu:2784` (SAGUARO_DS4_EXL3_NT) |
| DS4 HC_FUSE / ROUTE_FUSE / ROUTER_ROWS | `src/ds4/ds4_model.cu:1733,1746`; `src/ds4/ds4_kernels.cuh:149`, `ds4_kernels.cu:747`; `ds4_kernels.cu:4267` |
| DS4 sm_70 WMMA guards (#1578's change) | `src/ds4/ds4_gguf.cu:879,1012`; `src/ds4/ds4_iq.cu:1239` |
| #1360 ERNIE on DS4 | m126 merge `3d974a558` (e1/e2); ERNIE rows in docs/MODELS.md |
| #1243 DS4 W4A8 on AMD (RDNA4) | m126 merge `3d974a558` (`2291ed190`) |
| #1204 AVX1 IQ rows | `src/kernels/cpu/iq_avx1.cpp` + `ds4_iq_cpu.cpp` (DIVERGENCE GLM #3) |
| #1413 GLM dense one-token GEMV | `src/kernels/cuda/glm_dense_mv.cuh:3` (SAGUARO_GLM_DENSE_MV; sm_80+-gated as ported) |
| #1231 GLM DSA indexer fused (`5ad020ece`, merged 11-29 pre-base, taken in via u90) | `src/kernels/cuda/glm_dsa_indexer.cuh`; `gf::dsa_indexer` at `src/kernels/cuda/glm_fast.cu:6385` (per-device sm_80+ check, non-ROCm; `SAGUARO_GLM_DSA_INDEXER` default-ON, :6388-6390); callers `src/core/glm_fast_path.cu:7804-7806`, `src/core/glm_window.cu:530-532`; decl `include/maya/kernels/glm_fast.hpp:196-197`; inert on the fleet (T4 sm_75, P40 sm_61, gfx1201 HIP-excluded) — CHANGELOG.md:1484-1487 |
| #1417 pool idle-spin clock | pr-take-3 merge `c5fcf5f39` |
| #1412 markup rejection | pr-take-3 `c5fcf5f39`; `serve/frontend.py` |
| #1443 GLM dflash fuse + graphs | `src/core/glm_dflash.cu:147,890` |
| #1475 verify-window commit helper | `src/core/glm_dflash.cu`, `src/core/glm_mtp.cu` (commit helper) |
| #1500 GLM CPU row cost timed | `src/core/glm_prefill.cu:823,2524` (cpu_row_ms / kRowMs0) |
| #1493 prestage prop + CPU base | port `58945dd1a` (SAGUARO_GLM_PRESTAGE_PROP, SAGUARO_GLM_PREFILL_CPU_BASE) |
| `7cb3a7b26` provisional routes | `src/core/glm_window.cu:1651` (SAGUARO_GLM_WIN_PROV) |
| `d191c05e9` picture-checkpoint img hash | `src/program/generate.cpp:1385-1403` |
| #1286 second `</think>` close | 1.3.4 batch |
| #1441 (part) BatchSlot ring | earlier take (port log) |
| #1310/#1312/#1316 Hy4 kernel splits | bl50 |
| #1384 DFly2 AMD trap | 1.3.4 batch |
| bl48 IK2 drafting batch (5 commits) | `src/ik2/` (port log) |
| #1381 IK2 GPU1 experts before pinning | pr-take-2 |
| IK2 KV lend / TP | `src/ik2/ik2_main.cu:5612,6484` (SAGUARO_IK2_LEND); `:439` (SAGUARO_IK2_TP) |
| #1346 Ling RDNA matrix cores | `src/ling/ling_kernels.cu:1990` (SAGUARO_GLMD_MLA_DEC_RDNA) |
| #1369/#1370 Ling tp/layer-split; `eab472478` --layer-split N0,N1 | `src/ling/ling_main.cu:2702,2762`; m126 merge |
| #1398 Ling staged experts | m126/1.3.4 (port log) |
| #1050 vision card selection, `"gpu": false` | bl52 (follow-ups #926cd820b/#1e6124da2 to verify) |
| #1306/`5a7f16b4a` crash-vs-RAM | `serve/server.py:905,923` (crash page) |
| CMake native arch (3 commits) | `CMakeLists.txt:228-235` |
| QFN router residency bias (ours; cf. #1608) | `engines/qfn/src/program/generate.cpp:1396-1397,10722` (SAGUARO_ROUTE_PRIOR/ROUTE_RESIDENT/ROUTE_RESIDENT_MTP); `tools/test_repeatable_switches.py:65-67` |

## 8. GPU batches for the manager (nothing was run here)

- **4x T4 (sm_75):** DS4 LAYER_YIELD A/B under `--parallel 3` (agent_bench, ttft/latency/output — #1390); DS4
  graphs on/off bit-identical + speed (#1590); the DS4 exact-knob cluster as one batch (HC_MSN, ROUTER_ROWS
  pair, KV_ONE, FIN_FOLD, ROUTE_WARP/X_EARLY/PUB_FOLD, AR_POST/LATE_POST); DS4 store size classes if ssd-cache
  is on (#1045); HY4_LEND A/B on the Maya-S IQ2_S config (#1432); GLM: hc3 deadlock stress with DFlash2 ON
  (long decode + cancel storm), #630/#960 GLM batch, #1166 lookup on repeat-heavy agent text; MM3 32K
  prompt pipelined-vs-not (#1414); Ling top-k same-tokens + speed (#1521).
- **RX 9070 XT (gfx1201, HIP):** DS4 knob cluster re-measured (ATTN_PF is XTX-tuned); IK2 RDNA drafter Q8_0
  kernels if the drafter pack is Q8_0 (Q9); DS4 vision staging (#1400); #1580 retiming fixes.
- **P40 (sm_61):** none owed — the DS4 sm_70 guards are already ours and ERNIE runs; #952 is N/A (§4).
- **Mac M2 Max:** #941 prefix-state (upstream's KL checks at 1,415/12,015 tokens + a cancel-mid-read reuse test);
  nothing else in this survey touches Metal.
- **CPU-only (can run anywhere):** #1521's 10,800-case host equivalence; #1474's GPU-free stop tests; #1045's
  store layout tests; the rename-layer `--check` after each port.

## 9. Open questions

1. **Base point:** the plan says v1.1.78; git says the last wholesale intake is v1.1.90 (`aad6b12c5`). This
   report surveys v1.1.90..main. If items between v1.1.78 and v1.1.90 were never triaged, they need a pass
   (the 1.2.8-1.3.5 CHANGELOG entries suggest they were taken per-release).
2. **Inputs:** the plan's `plans/q1/upstream-1207/*.txt` are not in the worktree; lists were reconstructed from
   git + gh. If canonical lists exist, re-diff against them.
3. **DS4 `--ssd-cache`:** do our deployments run it? (#1045/#1580/#1564 rank on the answer; repo `configs/`
   holds only three examples, deployment configs are generated elsewhere.)
4. **DS4 `tp` usage on 4x T4** (#1566, #1450/#1460, the prof-wedge fix) and **Hy4 `tp` usage** (the oscarlius
   TP cluster) — both change LATER clusters into PORT batches.
5. **License policy:** confirm qwen4moe = IDEA-only (no code), per §2.
6. **IK2 multi-GPU lend/streaming:** is SAGUARO_IK2_LEND wired for the TP split, or single-card only? (d2291b3dd
   family.)
7. **P2P on the T4 rig:** #1450/#1414-style peer copies need a host-staged fallback (bl36 precedent) — confirm.
8. **Mixed NVIDIA+AMD PC:** none assumed (link-mode PRs #1275/#1437/#1245 graded N/A) — confirm.
9. **IK2 drafter pack quant on 9070 XT** (Q8_0?): decides whether the RDNA drafter kernels (`a0a5d83f5`) apply.
10. **The 66 unchanged PRs** keep 11-24 verdicts — confirm none were ported-and-forgotten since (the ledger §7
    covers the ones this survey could verify).