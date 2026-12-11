# REPORT-up-strata-1211 — upstream intake survey: Niko1221/Strata's open PRs

Ken 12-11: "go check the upstream repos for patches/ideas we can import".
REPORT ONLY — no code changes, no builds, no GPU runs (the cards serve other work; every GPU check is
listed for the manager at the end). Plan: PLAN-up-strata-1211.md. This is the third intake; the first is
REPORT-up-strata-1207.md (branch saguaro/q1-up-strata-1207), the second REPORT-up-strata-1209.md (branch
saguaro/q1-up-strata-1209). Neither is repeated here: items still open upstream are marked **carried** and
pointed at, not re-classified. The 12-09 survey's top 10, runners-up, bug-class tables (§1a-1d) and its
ALREADY-HAVE table are the baseline this report builds on.

## 0. Scope, inputs, method

- **Upstream**: Niko1221/Strata, `main` @ `7db50583b` (fetched read-only into this worktree's object store,
  `git fetch https://github.com/Niko1221/Strata.git main`; the plan's local clone at /data/llm/ref/strata-upstream
  was **not** read — outside the worktree, the same call the 12-09 intake made). `7db50583b` is dated
  2026-12-09 11:26 PST — the plan's premise "their main has not moved since 12-09 11:27 PST" **holds** against
  the current main. MIT (LICENSE; already credited in our NOTICE.md — nothing below is unlicensed).
- **Inputs** (the plan's two files, reconstructed as the 12-09 intake did — the originals under
  plans/q1/upstream-1211/ are not in this worktree or its git history and the run rules forbid reading outside
  it; see §8 open question 1):
  - `scratch/Niko1221_Strata.commits.txt` — `git log FETCH_HEAD --since="2026-12-09 18:00 -0800"` is
    **empty**: main has not moved since the window opened (its HEAD is 11:26 PST 12-09, an hour before the
    cutoff). This is consistent with the plan's own statement, and is why this intake is about PRs only.
  - `scratch/Niko1221_Strata.prs.txt` (+ `prs_raw.json` with bodies, `triage.tsv`) — **146 OPEN PRs created
    since 2026-12-10T02:00:00Z (= 2026-12-09 18:00 PST)**, via the GitHub API (`gh pr list --state open
    --json`): number, date, author, branch, draft flag, title, body. Plus **3 boundary PRs** created 12-09
    that the 12-09 report does not cite anywhere (checked against every PR number it names): **9095**,
    **9094** (loop-adapter prefill memory / cuBLAS handle — Loop, see §3 batch 6) and **8960** (NVFP4-G16 KV).
    146 + 3 = **149 — the plan's count**. Three of the 146 (9393, 9395, 9396, opened 12-11 16:22-16:59 UTC)
    post-date the plan itself; they are included and marked.
- **The gap between the two surveys, disclosed**: the 12-09 intake's snapshot was main `3c18849d1`, dated
  2026-12-08 07:09 PST. Main then moved 94 commits (12-08 07:09 → 12-09 11:26 PST, `scratch/gap_commits.txt`)
  which neither survey's window covers. The plan scopes this intake to the open PRs, so the gap is triaged at
  title level only, in §0.1 — the engine-relevant few are flagged for the manager, nothing is re-classified.
- **PR text**: `gh` works here (2.46.0). Bodies were read for every PR that is not skipped-by-plan (the plan's
  "judge by title" fallback was not needed); per-PR diffs were **not** fetched — classification is from
  title + body + the PR's own validation tables, and a port should re-read the branch against main before
  spending hours (the 12-09 §8.4 rule).
- **What is skipped, per the plan**: GUI / TUI / benchmark / Docker PRs are grouped, not itemised (§3 batch 6);
  the benchmark reports for our own cards are noted as data points. The plan's already-queued list is marked
  **ALREADY-QUEUED** and not repeated: strata 9342 9285 9283 9282 9295 9333 9353 9323 9204 9372 (basalt
  071a77177 0fe2b02ae and maya 1672 are other repos, outside this survey).
- **The plan's look-hard list**: 9363 + 9262 (reuse of what the engine holds when a client re-renders replies),
  9326 (suffix DFlash2 skip + restricted draft vocabulary), 9276/9240 (DFlash2 on splits), 9216 (Windows PLE
  lock), 9341 (AMD pageable weight copies wedge), 9291 (stale graphs after a head realloc), 9268, 9248, 9256 —
  all in §1/§3 batch 1, each checked against our tree with file:line.
- **Our tree**: saguaro/q1-rel-136-rc4 @ `cb90505ea7` (1.3.6-rc4). QFN (Qwen4-35B-A3B + Qwen3.8-Flash-Next,
  `engines/qfn`, CUDA + HIP + Metal), GLM/DS4/MM3/Hy4/IK2/Ling (`src/*`), `serve/`, `saguaro.py`. Hardware we
  care about, per the plan: T4 (sm_75), P40 (sm_61), RX 9070 XT (gfx1201, HIP), Mac Metal M2; "AMD = CUDA"
  (the plan's phrasing — read as: the AMD path is judged with the same exactness/speed bar as CUDA).
- **Structural fact still shaping every call** (12-09 §0, unchanged): Strata's Qwen4 engine is
  `engine/src/q4lite/` — a **different codebase from our `engines/qfn`**. "PORT" below means *re-implement the
  idea in engines/qfn (or host-side in serve/)*, not a patch that applies; effort estimates say so.
- **Method**: group the 149 by area in batches of ~25 (the plan's ask); for each decide ALREADY-HAVE (our
  file:line, opened this session) / NOT-APPLICABLE (why) / PORT (what it gives us, engine/backend, exact or
  not, agent-hours, risk) / IDEA / CHECK (a verification our tree owes before the call can be final). Bug
  fixes first (crash, wrong output, hang, OOM at start, Windows setup), then speed with their measured numbers
  (§1); the ranked top 10 follows (§2); the full tables in §3. Every file:line below was opened in this
  worktree this session.

### 0.1. The 94-commit gap on main (title-level triage only — outside the plan's scope)

Between the 12-09 snapshot (`3c18849d1`, 12-08 07:09 PST) and current main (`7db50583b`, 12-09 11:26 PST).
Mostly Strata-product work (GUI/TUI/web catalogs, the TUI/GUI fix merge `753025444e`, docs, tests — skipped per
the plan). The engine-relevant few, flagged for the manager (not classified, not ranked):

- `5173db0965` / `72d4d22e1e` — **HIP `--kv-grow` start race fixed**: pool_grow maps all of a layer's chunks
  before zeroing any (HIP only). Our elastic K/V grow/give-back is the 1.3.5/1.3.6 resident-elastic line
  (layer.cpp:712/:816/:1538 per 12-09 §5; the mac-growback branch is WIP on it) — **check** our grow path
  maps-then-zeroes per layer before any HIP kv-grow work lands. Related to §3 batch 1's 9174 check.
- `15217da2dc` — retry a busy Windows runtime state file during shutdown; `0b312f7667` — copy folders without
  `fs.cpSync` (its recursive form ends Node 24 on Windows for non-Latin paths, #8466); `309a310348` — desktop
  host stdin pipe / attach to a port holder (#8819). Windows host/setup family — their app host, but the
  1.3.5 Windows-setup bug class (§1 of the 12-09 report) is the same family; idea sources at most.
- `29529a2243` / `c19bed9bdf` — ngram: the SpecMoEOff++ PleTable batch functions compiled only with
  `STRATA_Q4_PLE_BATCH_BUILD`; PleReader keeps its 64-row stack path except in the q4_lite shape. PLE/ngram
  — relates to our pk2 PLE branch (WIP, 12-09 §8.6) and to 9334 (§3 batch 3); **check** when pk2 merges.
- `b9fb84f356` — merge int/next-iso: other model engines (Ling, Hy4-Flash) identical to main again; Qwen4-only
  changes fenced. An engine-fencing rule — **IDEA** for our own engine fences (we run Ling/Hy4 in `src/*`).
- `a3362f0b6b` — ling32: DevMat's bool conversion back to `p != nullptr`; Qwen4 asks `has_data()`. Ling —
  our `src/*` Ling path; portability note only.
- `b37e8026d1` — package_terminal ships `tools/qwen4_mtp_strata_rt.py` (the Qwen4 main-engine .strata route).
  Packaging; we have our own MTP runtime tooling (mtp.cpp) — NOT-APPLICABLE.
- `0f713f2667` — Qwen4 .strata start: resolve a "component:" engine so `--vision` is kept (#8834). Their app;
  our Qwen4 path has no vision (9248/9353 context) — NOT-APPLICABLE.
- `bd6bb7c1a7` / `5f7398a42a` / `bf001a5b45` — sycl_q4s_parity tolerance scaled by the row's largest value
  (test only, Intel); `7db50583ba` / `5dcc1fed6b` / `8eb55ca2cf` — Metal test_prompt_workspace fixture follows
  the architecture work (test only, Metal); `c3fe855558` — copy-tree test (test only). Test-infra — skipped.
- `7641d0cb2a` — agent environment: a proxy address with credentials is not passed on (#6358). Their app's
  agent env; a credentials-handling rule — IDEA at most.
- The rest are GUI/TUI/web/Benchmark/Docs/CI merges — skipped per the plan.

### 0.2. Status changes among the 12-09 recommendations (new information, not re-classification)

Queried via `gh api` this session. **Six PRs the 12-09 top 10 / runners-up recommended are now CLOSED
UNMERGED** — five of them within 19 seconds of each other (2026-12-10T03:15:13-32Z, a bulk close; `closed_by`
null): **#9037** (Low-VRAM Elastic VMM KV — 12-09 §2 #5), **#9092** (CUDA_STACK_BYTES — §2 #6), **#9093**
(EVICT_VRAM_PAGE_CACHE — §2 #8), **#9069** (fused_gr fmaf parity — §2 #7), **#9021** (CUDA graph UAF —
runner-up); plus **#8605** (dflash2 HIP wave32 — carried 12-07 #7), closed unmerged 2026-12-08T09:17:50Z
(before the 12-09 report ran — its "still open" note on 8605 was already stale). The ideas may live on in
successors (e.g. the DRAFT **9395** "Contiguous NativeDense/DFlash2 VRAM arenas and adaptive OS page-cache
drop" rides with the still-open #8985 and covers 9395/9093's ground; **9318** "HC_SOA128 hardened … gr_parity
& T0 verifiers" DRAFT is in the 9069 family) — but a port of §2 #5/#6/#7/#9 now targets the *idea*, not those
branches. **Still open**: 8765, 8809, 8806, 8985, 8847, 8945, 8950, 8859, 8795, 8791, 9107, 8908, 8916, 8988,
8625, 8624, 8640, 8529, 8512, 8213 (the 12-09 top 10 #1-#4/#8/#10 and the carried set are live).

### 0.3. What is genuinely new in this window (the shape of the 149)

1. **The conversation-reuse family** (9262 + its stacked 9363, with 9268/9277/9255/9153 around it): a
   serve-layer-only solution to "the agent client sends the reply back re-rendered (no `reasoning_content`,
   reordered tool args, a proxy's metadata tags) and the engine re-reads the whole prompt" — with the window's
   biggest measured number (first token **0.27 s vs 48-49 s** cold at 262K context, 22/22 + 12/12 continuations
   reused). We hold per-slot conversation state and resume by prefix (the REUSED line, generate.cpp:26735;
   pick_slot's held-prefix rule), but we have no serve-side re-injection of the engine's own tokens. §2 #1.
2. **The DFlash2 ecosystem maturing around our one refusal**: we still refuse `--draft dflash2` for Qwen4
   (generate.cpp:3759-3761, the 12-09 top 10 #1 gap, still unported), and upstream is now piling measured,
   bit-exact DFlash2 wins on top of it — 9326 (suffix skip + restricted vocab, **+11.7 % spec decode on a
   3090, -21.2 % drafting overhead, -217 MiB, 100 % bit-exact greedy**), 9169/9165 (gfx12 Linux RDNA4
   defaults, **+15..65 % bit-exact decode** — our card), 9194 (gfx1200 GEMM variant row, drafter GEMM
   0.71 → 0.61 ms, same results), 9276/9240 (the split/device crash fixes). None of these lands for us before
   the #1 port; they are its acceleration package (§2 #2).
3. **The larryllr opt-in speculation trio** (9392 COPRUNE expert pruning, 9393 DRIFT_GUARD verifier, 9396
   UNCERT_GATE telemetry — all new, 9395/9396 DRAFT): approximate-speed / exact-verification honesty patterns
   in the family of our exactness-first rules — IDEA sources (§3 batch 2).
4. **A FITQ 1.0 native engine** (9311 + 9310 Multi-LoRA + 9326's FITQ kernels, radbrad86): a new quant format
   and engine we do not ship — NOT-APPLICABLE as ports; 9326's two FITQ-independent commits are the carry-outs
   (§3 batch 3).
5. **The SYCL BMG series** (xiangyuT ×7: 9217/9215/9210/9199/9183/9182/9180, B70 numbers) and the rest of the
   Intel push — NOT-APPLICABLE (we do not run Intel), grouped in §3 batch 4.
6. **The bulk close** (§0.2) — six 12-09 recommendations gone unmerged; the live set is the §0.2 list.

## 1. Bug-class fixes (crash, wrong output, hang, OOM at start, Windows setup) — ranked

The plan's order: bug-class items first. Each line: the class, their fix, our state with the file:line opened
this session, and the call. Full detail is in the batch entry named.

**Crash / hang / wedge:**

1. **#9240 — crash: DFlash2 drafter loads on device 0, not the primary.** Windows HIP, primary ≠ 0, no layer
   split → access violation right after `verify: window up to 8 tokens`, 2/2 starts. Their fix is two lines
   (`df2.load(…)` takes `primary_device()`, not `0`; the embedding-in-VRAM check compares against the
   primary). **Ours has the same literal**: `df2.load(o.draft_model, 0, err)` (generate.cpp:6988; signature
   dflash2.hpp:45) while we support `SAGUARO_PRIMARY_DEVICE` ≠ 0 (generate.cpp:3936-3941, :4032-4039).
   **PORT — crash class, small (~2-4 h), low risk.** Our Qwen4 DFlash2 is refused (:3759-3761) — this is the
   **Flash-Next** path we run today. (§3 batch 1.)
2. **#9291 — crash: stale verifier CUDA graphs after a head buffer reallocates.** Their exact combination
   (`--prefill-head-alias` + `STRATA_VHEAD_BITPLANE=1`) is NOT-APPLICABLE — we have no vhead bitplane — but we
   hold the same guard shape: a head that comes back at another address → **ERR + exit** (generate.cpp:26720-
   26726). Their `bitplane_gen` generation-counter → graph-invalidation turns our clean exit into *continued
   operation*; the closed-unmerged runner-up #9021 (graph UAF on scratch realloc, §0.2) wants the same
   mechanism. **IDEA — one graph-invalidation-on-realloc pattern for head-alias + scratch (~6-10 h, medium
   risk: graph lifecycle).** (§3 batch 1.)
3. **#9276 — crash: layer-split hand-off undersized for a wide DFlash2 batch window** (#8929: `native ERR
   verify: batch rows out of range (init_slots)` → restart → 503). Their trigger (`STRATA_BATCH_WIDE_DF2`, a
   16-row build) is not in our tree, but the class might be: our burst-wide windows run at `kVerifyWideMaxT`
   under `SAGUARO_BURST_WIDE` (verify.cpp:853-854) while the hand-off rows come from
   `piped_mtp_handoff_rows(…, kVerifyMaxT)` (generate.cpp:11696-11697). **CHECK — can a burst-wide window
   under `--batch` + `--layer-split` hand off more rows than the `kVerifyMaxT`-sized buffer? ~2-4 h; small
   port only if it fires.** (§3 batch 1.)
4. **#9341 — hang/wedge: HIP pageable weight copies (ROCm userptr registration → fence timeout → GPU reset;
   their error string is our exact function `ExpertCache::fill_slot_blocking: unspecified launch failure`,
   expert_cache.cpp:704-733).** **ALREADY-HAVE on our HIP path** — staged through `blocking_staging_` (one
   H2D per expert, expert_cache.cpp:715-723) and the queued read path bounces (generate.cpp:15808-15816).
   Their hardware (4x MI50 gfx906) is not ours. Minor CHECK: whether `fill_slot_queued_parts`' multi-piece
   path (generate.cpp:19142-19151) also stages on HIP (~1 h). (§3 batch 1.)

**OOM at start / Windows setup:**

5. **#9216 — Windows: PLE-lock give-back logs RAM freed but available RAM does not rise → the expert arena
   falls back to file-backed experts.** Two causes: `unlock_resident` unlocks in 1 GiB pieces from a
   non-page-aligned pointer (shared pages → `ERROR_NOT_LOCKED` on every other piece) and `VirtualUnlock`
   leaves pages in the working set. Their fix: page-boundary pieces + a working-set-trim pass. **Ours has the
   same 1 GiB-piece loop from the given pointer** (platform/memory.cpp:106-111) and knows both quirks
   (expert_source.cpp:3501-3503, :4635-4638) — but we have **no runtime PLE give-back today** (our 1.3.5 fix
   is decision-time, generate.cpp:7468-7470, :10565), so the filed bug does not exist here; it goes live the
   moment a give-back is added (the complement-arena give-backs, expert_source.cpp:1575/:3630-3640, already
   route through `unlock_resident`). **CHECK ~2 h (is `impl_->data`, ngram.cpp:374, page-aligned? do the
   give-back pieces meet on page boundaries?) + port their pattern (~3-5 h) when a give-back lands.** (§3
   batch 1.)
6. **#9395 — OOM-at-start pressure: 490 individual `cudaMalloc`s waste 548 MiB to 2 MiB granule rounding**
   (+ the DFlash2 working buffers; + an adaptive OS page-cache drop covering the closed-unmerged #9093's
   ground). **Ours already prices the granule-rounded footprint** ("it over-prices, which is the safe side",
   native_dense.cpp:32-36); the contiguous-slab idea is 12-09 §1b #9040's open check. **PORT-idea — ~0.5 GB of
   VRAM back on the 16 GB cards (T4/9070 XT class); ~10-16 h, medium risk (allocator change); DRAFT,
   post-plan.** (§3 batch 2.)

**Wrong output (diagnostics and parsers):**

7. **#9335 — wrong output: `/health`, `/v1/models` and the ready line all claim images when the engine
   started without `--vision`.** Ours: the three surfaces derive from `svc.vision is not None` (server.py:
   9907, :4339, :6394; ready line :12538) with partial engine-side reconciliation (:6575-6576, :12305).
   Qwen4 carries no vision, so the live exposure is the vision engines (IK2/Hy4). **CHECK — do all three
   surfaces agree with the engine's actual capability when a config carries a vision section the engine drops?
   Small.** (§3 batch 2.)
8. **#9256 — wrong output: a closing inline-code backtick misclassified as an opening delimiter swallows a
   tool call.** NOT-APPLICABLE to our rule shape (ours is armed only for GLM-effort templates, server.py:7626,
   and its test differs — frontend.py:2046-2055 — their repro fails our `after.startswith(quote)` test;
   Qwen4 closes thinking on its own token, test_qwen4_frontend.py:196-206). **CHECK — one regression test of
   our #1058 ticks counter (frontend.py:1709-1710, :2108-2118) against "punctuation + closing backtick"
   immediately before a tool call (~1 h); adopt their parity-tracking fix first if `quoted_think_end` is ever
   armed for more templates.** (§3 batch 1.)
9. **#9174 — wrong-output family: elastic KV chunk mapping depends on the raw cell count, so a grow and its
   trim disagree by one chunk across a granule.** Sharpens 12-09 §5's #9036 ALREADY-HAVE: our host-side step
   rounds to pages (layer.cpp:815-823) but the **VRAM-side VMM chunk mapping was not verified this session**
   (layer.cpp:1435). Rides §0.1's gap commit `5173db0965` (the HIP kv-grow maps-all-chunks-before-zeroing
   race). **One CHECK covers both: confirm our physical chunk mapping depends only on the page-rounded cell
   count.** (§3 batch 2.)
10. **#9379 — silent wrong output (their shape): a fixed router stride of 10 mixing rows from different
    tokens on Qwen4 (K=8).** NOT-APPLICABLE — our remote-expert code is geometry-driven (remote_expert_opt.cu:
    161-174/:204 index `r.n_expert_`; layer.cpp:466-471 passes the compiled shape). Audit note: check for
    hardcoded router widths when touching remote-expert code. (§3 batch 2.)

**Not bug-class but bug-adjacent, noted once:** #9342 (queued — the "verify: timed out at layer 0" family,
12-09 §2 #2 reproduces by string) and #9232/#9213/#9203/#9190 (fail-early/validation/diagnostic IDEAs, §3
batch 3-4).

## 2. The top 10 (ranked; the full tables are §3)

1. **#9262 + #9363 (+ #9268, #9255 riding) — serve-layer conversation reuse.** The window's biggest measured
   win: first token **0.27 s vs 48-49 s cold at 262K**, 22/22 + 12/12 continuations reused, and it is
   **serve-layer only — no engine change**. We hold per-slot conversation state and resume by prefix (the
   `REUSED n` line, generate.cpp:26735; pick_slot's held-prefix rule) but have no serve-side re-injection of
   the engine's own tokens when a client re-renders a reply (stripped `reasoning_content`, reordered tool
   args, proxy tags). 9363's exact-text + no-U+FFFD + internal-whitespace rules are what keep the reuse
   *exact* — adopt together. Opt-in, match-gated, ~12-20 h with tests, low risk. Also closes the carried
   12-07 IDEA #8562 (thinking-budget wrap-up). **The cheap one; do it first.** (§3 batch 1.)
2. **#9240 — the device-0 drafter crash (Flash-Next path).** Two-line fix class, crash class, on a host shape
   we support (`SAGUARO_PRIMARY_DEVICE` ≠ 0). ~2-4 h. (§1 #1.)
3. **#9169 + #9165 (+ #9194 CHECK) — the gfx1201 default stack.** Our card: cap=4 + draft-conf=0.10 gives
   **+14.9 % to +64.8 % decode, 100 % bit-exact** (their numbers are Qwen4 on their engine; ours is Flash-Next
   — the A/B is owed, §6), and the 9-switch bit-exact parallel batch stack defaults switches we already carry
   (`SAGUARO_Q8_PACKED`, `SAGUARO_CKPT_POOL`, `SLOT_COPY_DIRECT`, … — arch_defaults.cpp:20-31's gfx12 table
   has 5 while gfx1151's has 10). #9194's per-arch GEMM variant table is the CHECK that rides it. ~7-14 h +
   card time, low risk (escape hatch `SAGUARO_GFX12_DEFAULTS=0`). (§3 batch 2.)
4. **#9292 — the AVX-512 IQ-down dispatch gap, found by reading our own code.** On an AVX-512 host neither
   `iq256x_rows` (guarded `!cpu_avx512_ok()`) nor `iq128x_rows` fires, so `nt >= 2` IQ down falls to the
   generic per-token loop (native_expert.cpp:455-467, :491-494) — while the exact rows already exist
   (`iq512_rows`/`iq512x_rows`, iq_avx512.cpp:554/:585, parity-wired for gate/up). Multi-token IQ down rows
   are exactly the spec-verify shape (windows up to 8 rows, CPU expert tier pool.cpp:1279). Their waitCPU:
   3.64 ms → fixed at T=16. ~4-8 h, bit-exact, low risk (extend qwen4_quant_exact.cpp:15 to AVX-512 +
   `nt >= 2`). (§3 batch 2.)
5. **#9326 (a)+(b) — suffix DFlash2 skip + dynamic 131K vocab band.** Rides 12-09 §2 #1 (our Qwen4 DFlash2
   refusal, generate.cpp:3759-3761 — still the biggest engine gap); the author states the two commits are
   FITQ-independent and cherry-pickable. **+11.7 % spec decode (551.5 → 616.0 tok/s), -21.2 % drafting
   overhead, -217 MiB, 100 % bit-exact greedy.** Our `--suffix-draft`/`copy_drafts` (generate.cpp:6914) is a
   different mechanism — CHECK whether an exact copy-ahead match should bypass the drafter pass. ~10-16 h when
   #1 lands. (§3 batch 1.)
6. **#9156 — kv-grow VRAM-first policy.** `kvg_ensure` takes expert-cache slots before asking the driver for
   free VRAM above the reserve; on a full cache + free VRAM, every grow evicts experts while VRAM sits unused.
   Their 1.26x decode at 252K is on a 24 GB card — **our 16 GB cards at long context are exactly this
   contention shape** (and the 1.3.5/1.3.6 reserve class is this policy's home). CHECK first (does any path
   already prefer driver VRAM?); ~8-14 h, medium risk. (§3 batch 2.)
7. **#9395 — contiguous VRAM arenas + adaptive page-cache drop.** ~0.5 GB of granule waste back on the 16 GB
   cards; rides 12-09 §2 #8 (#9040's slab check) and the still-open #8985; covers the closed-unmerged #9093's
   ground. ~10-16 h, medium risk, DRAFT post-plan. (§1 #6.)
8. **#9260 — Metal M1-M4 bit-exact decode/prefill optimization.** +28-30 % decode, +33 % prefill GPU, and a
   **7.6x long-context QSA-score fix, parity bit-exact** — "non-M5" includes **our M2**. Our Metal engine is
   separate (engines/qfn/metal) and its QSA prompt attention is stubbed (stubs.cpp:306); joins the 12-07 Metal
   series as a carried set. Large (kernel re-implementation, not a patch); the M2 pass is the manager's (§6).
   (§3 batch 3.)
9. **#9291's generation-counter idea — graph invalidation on realloc.** Turns our head-alias ERR+exit
   (generate.cpp:26720-26726) into invalidate+recapture, and is the one mechanism the closed-unmerged #9021
   (scratch-realloc graph UAF) also wants. ~6-10 h, medium risk. (§1 #2.)
10. **#9216 — the Windows PLE give-back pattern (page-boundary pieces + working-set trim).** The filed bug
    does not exist in our tree (no runtime give-back), but our `unlock_resident` carries cause (1) exactly
    (memory.cpp:106-111) and the complement-arena give-backs already route through it. CHECK ~2 h now; the
    pattern-port (~3-5 h) is pre-paid the moment a give-back lands. Relevant to the 1.3.5 low-RAM OOM class
    and our Windows source builds. (§1 #5.)

**The CHECK cluster** (each ~1-4 h, sharpens an existing claim rather than adding a feature — do them as a
batch): 9276 (hand-off rows under burst-wide + layer-split), 9335 (vision-capability surfaces), 9256 (ticks
regression test), 9174 (VMM chunk mapping vs page rounding — rides §0.1's HIP grow race), 9328 (resident +
elastic conflict), 9198 (mixed-GPU shape selection), 9341 (parts-path staging on HIP), 9194 (GEMM variant
table per arch), 9299 (Metal resident unused copies — unified-memory RAM), 9334 (pk2 prefetch width), 9258
(IK2 tile repack), 9147/9146/9164 (serve diagnostics trio). §6 lists the ones needing a card.

**Not ranked, per the plan:** the manager's ten ALREADY-QUEUED (9342, 9285, 9283, 9282, 9295, 9333, 9353,
9323, 9204, 9372 — §3 batch 1) and the six closed-unmerged 12-09 recommendations (§0.2 — their live
successors are 9395/9318/8985).

## 3. Full classified table — the 149 open PRs, in batches

Batches of ~25, appended as each is worked (the plan's ask). Calls: ALREADY-HAVE (our file:line, opened this
session) / NOT-APPLICABLE (why) / PORT (what it gives us, backend, exact-or-not, agent-hours, risk) / IDEA /
CHECK (a verification our tree owes before the call is final) / ALREADY-QUEUED (the manager's list, not
repeated). Bug-class items lead (§1 ranks them); speed items follow with their measured numbers.

### Batch 1 (24 items) — the plan's look-hard list + the reuse family + the queued ten

- **#9262** (pkailas, `serve: Qwen4 on strata-q4-lite continues what the engine holds when a client sends its
  replies back without reasoning`, opt-in `STRATA_QWEN4_REUSE`) — **PORT (serve layer; §2 #1)**. *What it
  gives us*: an agent client that sends earlier replies back without `reasoning_content` (or re-encoded, or
  with reordered tool args, or a scratchpad moved) resumes the engine's held state instead of re-reading the
  prompt from token 0 — the server puts the engine's own tokens for the diverged reply turn back. Covers
  #8562's thinking-budget-wrap-up case (a **carried IDEA** since 12-07), #8166 (re-encode), #8394 (tool-arg
  order), a moved scratchpad message, post-STOP tokens, and batch slots; per-request opt-out
  (`preserve_thinking: false`); one log line per request with the resumed figure and the reason. *Not fixable
  serve-side* (they say so): a prompt shorter than what the engine holds (re-ask after cancel, compacted
  history), a divergence outside a reply turn. *Our gap*: we hold per-slot conversation state and resume by
  prefix — the engine's `REUSED n` line (generate.cpp:26735), pick_slot's held-prefix rule
  (serve/test_slot_solo.py:6), `_think_resume` (serve/test_qwen4_tool_tags.py:100), `reasoning`→
  `reasoning_content` normalization (serve/qwen4_encoding.py:236-237, frontend.py:1289-1290) — but we have no
  serve-side re-injection of the engine's own tokens when the rendered history parts inside a reply turn; a
  stripped `reasoning_content` re-renders `<think></think>ANSWER` against the engine's held
  `<think>REASONING</think>ANSWER` and the resume shortens to the parting point (the same all-or-nothing
  token-id match 9268 exploits). *Backend*: serve/ (Python; their fix is serve-layer only, no engine change —
  the server already generates the reply's tokens, so it can cache and re-inject them). *Exact*: reuse is
  gated on the answer matching (name + parsed args for tool calls); the committed tokens stay the engine's.
  *Effort*: medium (~12-20 h with tests, our serve has the slot/held-read machinery to hang it on). *Risk*:
  low (opt-in env; match-gated; the not-fixable cases named and logged). **The window's biggest win is
  serve-layer and cheap for us.**
- **#9363** (DRAFT, po3dinok, stacked on #9262 — `preserve equivalent input tokenizations and respect edits
  inside replies`) — **PORT with #9262 (its exactness half)**. *What it gives us*: reuse a resident turn only
  when the decoded text matches **exactly** and carries no Unicode replacement character (whitespace-stripped
  matching would treat a real edit `a b`→`ab` as unchanged); preserve internal whitespace including tool-arg
  strings; keep reordered-named-arg support; don't quote raw reply excerpts in mismatch diagnostics. Their
  tests: `serve.test_qwen4_resident` / `test_qwen4_slots` / `test_q4s_overrun`, 74 passed. Their measured
  context (not a benchmark of this diff alone): RTX 3060 12 GB, Qwen4 Compact, CUDA q4-lite 0.1.77, 262 000
  context, one MTP draft — prefix reused on **22/22 short and 12/12 ~45k-token continuations, ~0.27 s to first
  token vs 48-49 s cold**. DRAFT: rebase after #9262 lands. *Our side*: same serve-layer shape as #9262; the
  exact-text + no-U+FFFD + internal-whitespace rules are what keep a reuse **exact** — adopt them together,
  not separately. *Effort*: folds into #9262's estimate. *Risk*: low with the match gate.
- **#9268** (soypsi, `strip proxy metadata tags from prompt text so the resident prefix is reused`) —
  **IDEA / PORT-with-#9262 (small Python)**. *What it gives us*: a client proxy (billion-context) writes
  `<acp tokens="16" type="tool:bash" …>` tags into message text; the model never generates them, so a replayed
  reply containing a tag no longer matches the engine's ids and the token-id prefix reuse resets to 0 — the
  whole prompt is re-read (their log: `start=0 fed>0`; with the tag removed: `start=fed`). Fix:
  `strip_proxy_markers()` removes the tags before rendering, only when a message contains `<acp `; 2 new tests
  + 25 existing pass, `tools/check --only py-serve` 2812 passed. *Our side*: our resume is token-id based too
  (9262's gap), so an injected tag would break ours the same way — no evidence our current clients inject tags
  into text, so this is insurance paired with the #9262 port, not a live bug. Their honest limit: a tag the
  model itself wrote needs the engine's generated ids replayed — that is #9262's re-injection. *Effort*:
  ~1-2 h. *Risk*: low (no-op without the tag).
- **#9326** (DRAFT, radbrad86, `lossless suffix DFlash2 skip, dynamic 131K vocab band, and FITQ MoE
  verify/overlap speedups`) — **split call**. (a) *suffix DFlash2 skip* (copy straight from history on exact
  copy-ahead matches instead of running the neural drafter — repeating/editing code or JSON) and (b) *dynamic
  restricted DFlash2 vocabulary* (131K + 276 specials, automatic full-vocab fallback on rare/non-Latin tokens,
  ~-47 % draft LM-head bandwidth, **-217 MiB VRAM**, no vocab file): **PORT-when-Qwen4-DFlash2-lands** — these
  ride 12-09 §2 #1 (our refusal, generate.cpp:3759-3761, still unported); the author states commits
  `7afbfa4` (suffix skip) and `2824b77` (vocab band) are **FITQ-independent and cherry-pickable onto main for
  stock GGUF serving**. Their numbers (RTX 3090, Qwen4-35B-A3B, single-user spec): **+11.7 % (551.5 → 616.0
  tok/s), -21.2 % DFlash2 drafting overhead, 100 % bit-exact greedy** (every token matches baseline). *Our
  vocab*: static `--draft-vocab` / `mtp/draft_vocab.bin` (generate.cpp:29451) — theirs is a dynamic band with
  fallback (12-09 §4a already noted our `--draft-vocab` shape via #9018; the dynamic band + fallback is the
  addition). *Our suffix*: `--suffix-draft` with `plan_limits.copy_drafts` (generate.cpp:6914) — a different
  mechanism (copy-drafts extend the verify plan; the neural drafter still runs) — **CHECK** whether an exact
  copy-ahead match should bypass the drafter pass on our side too when DFlash2 lands. (c)+(d) *the FITQ fused
  `plan+rot` + single-launch `u1f` verify kernels and the FITQ dense-shared-expert side-stream overlap*:
  **NOT-APPLICABLE** — FITQ is a new engine/format (#9311) we do not ship. DRAFT, stacked on #9311 (the five
  PR commits are `7afbfa4..48bd8a2`). *Effort* (a)+(b) when #1 lands: medium (~10-16 h). *Risk*: low
  (bit-exact by their measurement; the fallback keeps rare tokens exact).
- **#9276** (cjmckenna, `layer split: size the hand-off for a wide DFlash2 batch window`, fixes #8929) —
  **CHECK (their trigger is not in our tree; the class might be)**. *What they fix*: 2-GPU layer split, 16-row
  build (`-DSTRATA_WINDOW_MAX_T=16`), `--batch-groups 1`, `STRATA_BATCH_WIDE_DF2=1`, two overlapping requests
  → `native ERR verify: batch rows out of range (init_slots)` → engine restart → HTTP 503. Cause: the
  split's hand-off buffer is sized by `hrows` (`kVerifyNarrowT` = 8) while a wide DFlash2 batch window carries
  each slot's token plus drafts up to `batch_max_t()` (16); failing windows had 10 rows. Fix: for one serial
  group with DFlash2 slot drafts, `hrows = max(hrows_base, min(batch_max_t(), kVerifyMaxT))`; default path
  byte-unchanged in behaviour (greedy hashes, 2x RTX 3090, CUDA 13.3, UD-Q4_K_XL, `--spec 6 --draft-conf 0.35
  --draft-tap block-input --batch 2`). *Our side*: no `STRATA_BATCH_WIDE_DF2`, no 16-row build flag (the
  dflash2 window cap is `--draft-cap`, by card class — generate.cpp:1064, :1325, draft_cap.hpp:1); our
  hand-off rows come from `piped_mtp_handoff_rows(n_groups, pm_group_rows, kVerifyMaxT)` (generate.cpp:11696-
  11697) and the guard is `batch_rows_error(…, handoff_rows_ > 0 ? handoff_rows_ : kVerifyMaxT)` (verify.cpp:
  4713-4715); burst-wide windows run at `kVerifyWideMaxT` under `SAGUARO_BURST_WIDE` (verify.cpp:853-854;
  verify_kernels.cu:1379 `kResidentPlanMax >= kVerifyWideMaxT * 8`). **CHECK**: can a burst-wide window under
  `--batch` + `--layer-split` hand off more rows than the `kVerifyMaxT`-sized buffer? Our guard fails the
  window cleanly (their error string family — the same `verify: … out of range` strings 12-09 §2 #2 reproduces
  by), but a clean error under a configuration a user can reach is still a bad start. *Effort*: ~2-4 h for
  the check, small port only if the check fires. *Risk*: n/a.
- **#9240** (Stickman803, `DFlash2: load the drafter on STRATA_PRIMARY_DEVICE, not device 0`) — **PORT
  (crash class; small; §1)**. *What they fix*: with the primary device ≠ 0 and no layer split, the DFlash2
  drafter still loads on device 0, away from the verifier whose taps it reads → access violation
  (`0xC0000005` in `amdhip64_7.dll`) right after `verify: window up to 8 tokens`, 2/2 starts (Windows HIP,
  RX 6700 XT as device 1 + RX 6600 as device 0, gfx1031/1032, UD-IQ4_XS, `--draft dflash2 --spec 8`,
  `--peer-device 0` to keep `--layer-split auto` away). Fix: two lines — `df2.load(…)` takes
  `primary_device()` instead of `0`, and the embedding-in-VRAM check compares `df2.device()` with
  `primary_device()`; unset primary = 0, default unchanged. After: starts and decodes (90.8/84.7/102.5 tok/s,
  246-260 of ~350 drafts accepted). *Our side*: the same literal — `df2.load(o.draft_model, 0, err)`
  (generate.cpp:6988; the signature's second parameter is the device, dflash2.hpp:45, opened) — while we do
  support `SAGUARO_PRIMARY_DEVICE` ≠ 0 for multi-GPU non-split runs (generate.cpp:3936-3941, :4032-4039,
  :4548-4565; primary ≠ 0 with a layer split is refused, :4007-4009) and our DFlash2 is Flash-Next-only
  (:3759-3761). The drafter's buffers are prepared against the verifier's device (`df2.prepare(ver.tap_dev(),
  err)`, generate.cpp:29457) but the pack itself lands on 0 — the same wrong-device class on any multi-GPU
  host running with a non-zero primary. *Backend*: QFN generate.cpp, arch-independent (their repro was Windows
  HIP; the fix is device placement). *Exact*: yes (placement, no arithmetic). *Effort*: small (~2-4 h with a
  multi-GPU start test). *Risk*: low. **A real crash-class port even though our Qwen4 DFlash2 is refused —
  this is the Flash-Next path.**
- **#9216** (StylishSun, `Windows: giving back the PLE table's lock frees its RAM, so the expert arena can
  load`, fixes the give-back half of #8918) — **CHECK + idea source (Windows; §1)**. *What they fix*: on
  Windows, when the expert arena is short of RAM the engine gives back the PLE table's lock; it logs the whole
  table given back but available RAM does not rise, so the arena still falls back to file-backed experts. Two
  causes: (1) `unlock_resident` unlocks in 1 GiB pieces from the table's **non-page-aligned** data pointer —
  neighbouring pieces share a page, the first unlocks it, `VirtualUnlock` then refuses the next piece with
  `ERROR_NOT_LOCKED` and every other piece stays locked; (2) `VirtualUnlock` only removes the lock — the pages
  stay in the working set, so "available" never rises. Fix: pieces meet on page boundaries + a second
  `VirtualUnlock` pass (`trim_resident`) takes unlocked pages out of the working set (they land on the standby
  list). Measured (96 GB RAM, Qwen3.8-Flash-Next IQ3_S, 26.8 GiB table — our model family, `STRATA_RAM_KEEP_
  GIB=8`): available after give-back **54.25 → 81.17 GiB**, arena **falls back → loads**. *Our side*: the same
  machinery exists — Windows `lock_resident` via working-set minimum + `VirtualLock` (platform/memory.cpp:24-
  59), the PLE table locked at start (ngram.cpp:363-379; POSIX `mlock` with the failure-downgrade note,
  :391-413); our `unlock_resident` **is the same 1 GiB-piece loop from the given pointer** (memory.cpp:106-
  111, opened) — cause (1) applies to any give-back whose pointer is not page-aligned; and we know both
  quirks (expert_source.cpp:3501-3503 `ERROR_NOT_LOCKED` for an unlocked range; :4635-4638 "VirtualUnlock on
  pages that are not locked does exactly that [standby list]"). But we have **no runtime PLE-lock give-back
  today** — our 1.3.5 fix is decision-time (`expert_tier_want` counts the tier for every config shape + the
  mlock-failure downgrade, generate.cpp:7468-7470, :10565; ple_auto_test.cpp:347-357) — so the filed bug does
  not exist in our tree; it goes live the moment a give-back is added (the complement-arena give-backs,
  expert_source.cpp:1575/:3630-3640, already route through `unlock_resident`). **CHECK**: is `impl_->data`
  (ngram.cpp:374) page-aligned, and do the complement give-backs' pieces meet on page boundaries? If a PLE
  give-back is ever added, port their page-boundary + working-set-trim pattern (small). *Backend*: QFN
  host-side (Windows). *Exact*: yes. *Effort*: check ~2 h; the pattern-port ~3-5 h if a give-back lands.
  *Risk*: low. **Relevant to our Windows source builds and the 1.3.5 low-RAM OOM class.**
- **#9341** (unverbraucht, `HIP/AMD: stage pageable weight copies instead of pin-in-place`) — **ALREADY-HAVE
  (the shape) / NOT-APPLICABLE (the hardware)**. *What they fix*: 4x MI50 (gfx906, ROCm 7.14, XNACK on,
  `amdgpu.noretry=0`), multi-GPU layer-split load of **Qwen3.8-Flash-Next** wedges 8/8 during the startup
  expert-profile fill: ROCclr copies a pageable source ≥ 1 MiB by locking the source pages as a GPU userptr
  and keeping them → one userptr registration per ~1.38 MB expert copy, thousands per stage → a compute-queue
  fence timeout the copy's own error handling cannot catch → unrecoverable queues, GPU reset. Their error
  string is **our exact function**: `ExpertCache::fill_slot_blocking: unspecified launch failure`
  (expert_cache.cpp:704-733, the error at :728). *Our side, opened*: the HIP path already stages — "Bound
  HIP's pageable-source staging to one expert instead of repeatedly registering regions of the mmap"
  (expert_cache.cpp:715-723: memcpy into `blocking_staging_`, then one H2D from the staging buffer) — the same
  root cause, bounded; and the queued read path goes through a bounce buffer ("read_direct through a bounce.
  Pageable: `fill_slot_queued`", generate.cpp:15808-15816). The CUDA branch copies pageable straight
  (:724-726) — the wedge is ROCm's userptr registration, not CUDA's pinned path. *Why not applicable*: gfx906
  / MI50 is not a card we run (ours is gfx1201) and a 4-card AMD layer-split load is not our shape. **CHECK
  (minor)**: whether `fill_slot_queued_parts`' multi-piece path (generate.cpp:19142-19151) also stages on HIP
  or copies the mmap source directly — the parts path is the lazy refill's. *Backend*: QFN HIP. *Exact*: yes.
  *Effort*: n/a (have it); the parts-path check ~1 h. *Risk*: n/a.
- **#9291** (osnoser1, `core: invalidate verifier graphs when --prefill-head-alias reallocates vhead
  bitplane_`) — **PARTIAL ALREADY-HAVE + IDEA (§1)**. *What they fix*: `--prefill-head-alias` with
  `STRATA_VHEAD_BITPLANE=1`: prefill frees the output head's `bitplane_` buffer and
  `vhead_bitplane_create()` reallocates it at a new device address; captured verifier CUDA graphs still hold
  the stale pointer → `verify: an illegal memory access` on the next decode step (RTX 3060 Ti sm_86, Qwen4
  GSQ-RCO-IQ3_XXS, 262K context). Fix: a monotonic `bitplane_gen` counter on `NativeHead`, checked in
  generate.cpp, invalidates captured verifier graphs on reallocation; plus opt-in `STRATA_VHEAD_PINNED_RAW=1`.
  Measured: the 256K suite goes **CRASH → PASS (0 errors, 100 % bit-exact)**, new-code 211.9 → 221.3. *Our
  side, opened*: `--prefill-head-alias` exists (generate.cpp:1034, :1304, :3618, :7201-7223 — the head is the
  prompt workspace between request phases) and we already know the stale-graph class and guard it: "the verify
  windows' captured graphs read the head at the address of their capture" → if the head comes back at another
  address, **ERR + exit** rather than crash (generate.cpp:26720-26726). We have **no vhead bitplane** (no
  `vhead`/`VHEAD` anywhere in engines/qfn/src; the only bitplanes are the Q2_0 CPU kernels, q2_avx2.cpp:153-
  267) → their exact crash combination is NOT-APPLICABLE. **IDEA**: their generation-counter → graph-
  invalidation would turn our ERR-exit into *continued operation* (invalidate + recapture) — the smoother fix
  for the guard we have, and the same pattern the closed-unmerged runner-up #9021 (graph UAF on scratch
  realloc, §0.2) wants: one graph-invalidation-on-realloc mechanism (a head/scratch generation) serving both.
  *Backend*: QFN (CUDA graphs; HIP too). *Exact*: yes (graph lifetime). *Effort*: ~6-10 h if we build the
  generation pattern for head-alias + scratch realloc together. *Risk*: medium (graph lifecycle).
- **#9248** (Sisyphbaous-DT-Project, `keep layer-major prefill for text tails after cached images`) —
  **NOT-APPLICABLE (we do not carry the path it repairs)**. *What they fix*: multi-turn vision chats resend
  the history with earlier images; `Prefill::lm_prepare()` rejected layer-major prefill whenever
  `embd_rows != nullptr` even after every image hit the prefix cache and the active read range was pure text,
  so long text continuations in any conversation that ever held an image stayed on the slow chunk-major path.
  Fix: check only the active read range. Measured: **+99.4 % (744.9 → 1485.3 tok/s), TTFT 29.07 → 14.62 s**
  (RTX 4070 Laptop 8 GiB, Qwen4 UD-IQ4_XS, `STRATA_PREFILL_LAYER_MAJOR=1` vs `0`, 640x480 PNG cached at
  RESUME=359, 3/3 marker recall). *Our side, opened*: there is **no layer-major prefill path in our tree**
  (no `layer_major` / `LAYER_MAJOR` / `lm_prepare` anywhere in engines/qfn); our prefill is chunk-major with
  a layer loop (prefill.cpp:3316), and the per-row image check is **already range-aware**: a row only loses
  batching when that row actually carries an embedding — `if ((embd_rows && embd_rows[p0 + t]) || tok < 0 ||
  …) batched = false` (prefill.cpp:3787), with the row copied/staged per position (:3809-3824). The
  `embd_rows == nullptr` gate at prefill.cpp:3302 is the layer-**pause** feature (P125j STOP-between-layer-
  passes), not a speed path. And our Qwen4 path carries no picture input (qwen4_encoding.py handles
  reasoning/content/tool_calls only; the picture engines in our tree are the vision families) — the
  vision-chat scenario does not arise for Qwen4 here. *Note*: if their layer-major prefill is ever ported (a
  q4_lite speed feature), 9248's active-range check is part of the package. *Effort*: n/a.
- **#9256** (Sabbo, `Fix swallowed tool calls after closing inline-code backtick`) — **NOT-APPLICABLE
  (different rule shape) + CHECK note (§1)**. *What they fix*: their `OutputParser._quoted_think_end()`
  misclassifies a closing backtick preceded by punctuation as an **opening** quotation delimiter, so
  ``Replace with `return view;`</think><tool_call>`` leaves the parser in reasoning and **swallows the tool
  call** — coding agents silently stop without executing the tool. Pure-Python repro (no inference), Qwen4-35B-
  A3B UD-IQ4_XS; fix: existing backtick-parity tracking recognizes closing single inline-code backticks;
  79/79 parser tests + `check_every_split` regression + streaming fragment sizes 1/8/4096. *Our side, opened*:
  the quoted-thinking-end rule is armed **only for GLM-effort templates** (`quoted_think_end=
  getattr(self.template, "glm_effort", False)`, server.py:7626; #1407, frontend.py:1690) and its test is
  different: the tag is kept as reasoning only when the reasoning tail ends in a quote char **and the text
  after the tag starts with the same quote char** (frontend.py:2046-2055) — their repro fails the
  `after.startswith(quote)` test, so our parser ends the thinking correctly. Qwen4 closes thinking on its own
  token (test_qwen4_frontend.py:196-206; the flag is off for it). The quoted-tool-call rule (Strata #1058: a
  `<tool_call>` inside a code fence or inline code is text — "an example `rm -rf` must not run") is a separate
  mechanism with its own tracking: fence/line/ticks (frontend.py:1709-1710), snapshot → track → `_in_code()`
  → restore (:2108-2118), tested at test_tools.py:114 and test_server.py:4394/:4415. **CHECK**: (i) if
  `quoted_think_end` is ever armed for more templates, adopt their parity-tracking fix first; (ii) one
  regression test of our #1058 ticks counter against "punctuation + closing backtick" immediately before a
  tool call (the ticks logic was not fully read this session — flagged, not claimed broken). *Effort*: the
  test ~1 h; a port only if a template arms the flag. *Risk*: n/a.
- **#9277** (DRAFT, SageBilt, `opt-in prefix reuse for conversations whose pictures are unchanged`,
  `STRATA_Q4_PICTURE_REUSE`) — **IDEA (rides the reuse family; our Qwen4 has no pictures)**. Their q4-lite
  reuses a conversation's prefix when the pictures are unchanged between turns. Our side: no picture input on
  the Qwen4 path (9248's evidence above), so the unchanged-picture case does not arise for Qwen4; for the
  vision engines our serve keeps conversations at slots (pick_slot's held-prefix rule, test_slot_solo.py:6).
  An idea if picture conversations become a workload on IK2/Hy4. DRAFT. *Effort*: n/a now.
- **#9255** (UntaggedRui, `say why a resident conversation is not reused, instead of a silent reused=0`) —
  **IDEA (diagnostic; small; pair with #9262)**. Their q4-lite logs the reason a resident conversation was
  not reused. Our side: the engine logs `REUSED n` (generate.cpp:26735) and serve logs "prompt read
  continued: N of M tokens reused" for cut reads (test_priority.py:998 shape) — but a silent 0 with no reason
  is the same gap #9262's log line ("qwen4 reuse: N of M prompt tokens resumed, … ; \<reason\>") closes.
  Small serve-side addition; land it with the #9262 port. *Effort*: ~1-2 h. *Risk*: low.
- **#9153** (DRAFT, olayying, `opt-in host-RAM prompt-end checkpoint pool for prefix reuse`) — **IDEA /
  CHECK (rides the reuse family; the 12-09 measured negative governs)**. A host-RAM checkpoint pool at prompt
  ends for prefix reuse. The 12-09 §3h measured negative result rules this family: the prompt_cache_root
  root-checkpoint split **cost 16-38 % of 4K prompt speed** on spill cards (the `be5cfe6511`/`aa611eaf72`
  revert); we carry `--prompt-cache-root` (generate.cpp:993, default 2048 per 12-09 §3h) with that lesson. A
  host-RAM pool trades RAM for reuse — a different axis, but decide it **after** the #9262 serve-layer reuse
  lands (that one needs no engine checkpoints and is strictly the better first step). DRAFT. *Effort*: n/a
  now; re-rank if #9262 proves insufficient for re-ask-after-cancel / compacted-history cases (9262's named
  not-fixables are exactly where a checkpoint pool would pay).
- **ALREADY-QUEUED (the manager's list — noted, not re-classified, not ranked):**
  - **#9342** (Joe11221) — fix "verify: timed out at layer 0" (#267) with pipelined windows when a prompt
    borrows a stage's experts (layer split, `--pipeline-windows 2`, `STRATA_PIPED_CONCURRENT=1` +
    `STRATA_PW_WITH_BATCH=1`; the zero-doorbell graph never rings the layer-0 doorbell the service waits
    for; 20 s window failure; three engine exits in ten minutes then the server stops restarting). The #267
    timeout-string family is the one 12-09 §2 #2 reproduces by string.
  - **#9285** (mstrent) — prefill: fused Turing downs for Qwen4 UD-IQ3_XXS / UD-Q4_K_XL (IQ3_S, IQ4_XS, Q4_K,
    Q5_K, Q6_K) behind `STRATA_PF_FUSED_SM75` (T4 = sm_75, the shipped quant).
  - **#9283** (mstrent) — prefill: warp-specialized fused expert kernel on Turing, opt-in
    (`STRATA_PF_FUSED_W8=1`).
  - **#9282** (mstrent) — prefill: tensor-core GDN scan on Turing (sm_75).
  - **#9295** (mstrent) — Turing QSA prompt path: conflict-free attention partials, call-sized block-scorer
    ranges (bitwise).
  - **#9333** (mstrent) — fused_gr: Turing defaults the Q8 hyper-connection read to the sm_80+ fast pair
    (rides near the 12-09 §2 #7 fmaf-parity audit of fused_gr.cu).
  - **#9353** (nopeee535) — strata-q4-lite: a picture request waits for the batch slots instead of failing
    with HTTP 400.
  - **#9323** (csyujianghong) — serve: a stop closes the vision encoder's pipes when the reader already died.
  - **#9204** (joshuaswarren) — q4lite GDN: run the commit through the state-only kernel (dead output math
    dropped).
  - **#9372** (Stickman803) — prefill: the peer's expert rows go uncomputed when the int8 size floor turns a
    short chunk's layer off.

### Batch 2 (28 items) — engine exactness, per-arch defaults, KV formats, the new opt-in trio

- **#9292** (osnoser1, `cpu/native_expert: opt-in AVX-512 iq512_rows dispatch`, `STRATA_IQ512_DOWN=1|2` +
  `_MIN`) — **PORT (CPU, exact; small-medium)**. *What they fix*: `native_down_rows_impl` did not dispatch
  multi-token batches (`nt >= 2`) of IQ down projections (IQ2_XXS/IQ2_XS/IQ2_S/IQ3_XXS/IQ3_S) to `iq512_rows`,
  falling back to single-token `dot.dot` — **waitCPU 3.64 ms at T=16** (Ryzen 9 9950X Zen 5, RTX 3060 Ti,
  GSQ-RCO-IQ3_XXS, `--spec 4 --lookup-max-t 16`). Fix: opt-in `=1` `iq512x_rows` / `=2` `iq512_rows` on
  AVX-512 with a MIN threshold (default 2). *Our gap, opened*: `native_down_rows` dispatches Qwen4's i-quant
  downs (UD-IQ1_S .. UD-IQ3_S, `nt >= 2`) to `iq256x_rows` **only when `cpu_avx2_ok() && !cpu_avx512_ok()`**,
  and to `iq128x_rows` only on an AVX1-only host (native_expert.cpp:455-467) — on an AVX-512 host (Zen 4/5,
  Ice Lake+) neither fires and `nt >= 2` IQ down falls through to the generic per-token ggml `vec_dot` loop
  (:491-494). The exact AVX-512 rows already exist in our tree: `iq512_rows` / `iq512x_rows`
  (iq_avx512.cpp:554/:585; :305 "the same 64-value decode, but summed as ggml's AVX2 dots sum" — the exact
  class, `iq512x_supported` = VPOPCNTDQ+VL, :253/:581), wired for gate/up (native_expert_parity.cpp:190). We
  run speculative verify (windows up to 8 rows) with the CPU expert tier (pool.cpp:1279) — multi-token IQ down
  rows are exactly the verify shape. *Gives us*: CPU expert prompt/decode speed on AVX-512 hosts at `nt >= 2`,
  bit-exact (the x-rows keep ggml's float order; qwen4_quant_exact.cpp:15 already tests `native_down_rows` at
  1..8 tokens bitwise-equal to ggml-cpu's vec_dot — extend it to AVX-512 + `nt >= 2`). *Backend*: QFN CPU.
  *Effort*: ~4-8 h. *Risk*: low (exact rows, parity-tested class); their opt-in + MIN threshold is the safe
  landing shape. **A genuine port found by reading our own dispatch.**
- **#9169** (CyberZenSec, `gfx12: default DFlash2 to cap=4 and draft-conf=0.10`) — **PORT (our card; small;
  §2 candidate)**. *What they fix*: on Linux RDNA4 (gfx1200/gfx1201) `dflash2_auto_cap` returned 0 (uncapped
  `--spec 8`) and `draft_conf` stayed 0.0 (no pruning) → full T=8 verify windows every round; T=8 windows are
  disproportionately costly on RDNA4 HIP relative to T=4 → cap 4 + conf 0.10 gives **+14.9 % to +64.8 % faster
  decode out of the box, 100 % token-for-token bit-exact greedy** (target-verified speculation). Escape
  hatches: explicit `--draft-cap`/`--draft-conf` (0 disables), `STRATA_GFX12_DEFAULTS=0`,
  `STRATA_DEFAULTS=026`; Windows gfx12 unchanged; stacks cleanly with #9165. *Our gap, opened*:
  `dflash2_auto_cap(uma, cc_major)` — draft_cap.hpp:12-16: uma→5, cc_major 12→6, **everything else→0 (no
  cap)**; `cc_major` is 0 on HIP (draft_cap.hpp:8) → our gfx1201 runs uncapped `--spec` windows with no conf
  pruning (the call site generate.cpp:7005; `draft_conf` default 0.0, :1063) — the same "before" state on our
  **Flash-Next DFlash2** path (Qwen4 DFlash2 is still refused, :3759-3761, 12-09 §2 #1). Our escape-hatch
  convention exists (`SAGUARO_GFX12_DEFAULTS` — arch_defaults.cpp:21-22). *Gives us*: bit-exact decode speed
  on the RX 9070 XT for the DFlash2 path we run today; the same row comes free if/when Qwen4 DFlash2 lands.
  Their numbers are Qwen4 DFlash2 on their engine — the direction is measured on the R9700/gfx1201 family; our
  A/B is Flash-Next on the 9070 XT (manager §6). "recommend, never force" (draft_cap.hpp:1) is our own
  convention — it matches. *Backend*: QFN (draft_cap + the gfx12 defaults). *Exact*: yes (cap/conf are window
  policy; verification is the target's). *Effort*: ~3-6 h + the card A/B. *Risk*: low.
- **#9165** (CyberZenSec, `gfx12: enable bit-exact ROUTE_WIN, Q8_PACKED, and parallel batch stack by
  default`) — **PORT (our card; small-medium)**. *What they do*: on Linux RDNA4 default
  `STRATA_ROUTE_WIN=1` + `STRATA_Q8_PACKED=1` + the 9-switch exact parallel batch-slot stack
  (`STRATA_CKPT_POOL=1`, `CKPT_POOL_READY=4`, `SLOT_CKPT_MOVE=1`, `SLOT_COPY_DIRECT=1`, …, mirroring
  `gfx11_discrete_parallel_env` / `parallel_stack_table`) — all inside `gfx12_extra.hpp`, **100 %
  token-for-token bit-exact**, honoring `STRATA_GFX12_DEFAULTS=0` / `STRATA_DEFAULTS=026` / any explicit
  `NAME=0`; 3 files, +85/-2. *Our side, opened*: the mechanism exists — arch_defaults.cpp per-arch tables with
  the `SAGUARO_GFX12_DEFAULTS=0` escape (:20-31); our **gfx12 table carries 5 switches** (:24-28: GDN_HEAD,
  GDN_PP, GDN_CONVL2, GDN_NOY, CVEC_FUSE) while the packed/parallel family sits only in the gfx1151 table
  (:47-57: Q8_PACKED "+2.3 % (S26)", Q6_PACKED, MMVF_ROWS, ATTN_LANECELL, EXPERT_V2, TSUM, LFUSE, GDN_SPLIT,
  QFUSE, PLE_BATCH, SH_STREAM). We already carry most of their stack as switches: `SAGUARO_Q8_PACKED`
  (native_mmvq.cu:2014/:2307/:3265; native_dense.cpp:407/:567 — a **lossless** load-time repack,
  native_mmvq.hpp:103), `SAGUARO_CKPT_POOL` (generate.cpp:353-359, :12195, :13554), `SLOT_COPY_DIRECT`
  (:16189-16191), `SLOT_COPY_BATCHSYNC` (:402), `SLOT_CKPT_MOVE` (:12195). **ROUTE_WIN is not in our tree**
  (grep empty) — idea source (a router-window switch). *Gives us*: bit-exact batch-slot + decode speed on the
  9070 XT by defaulting switches we already carry and measured on gfx1151 (Q8_PACKED's +2.3 % is an S26 number
  — a gfx12 A/B is owed). *Backend*: QFN HIP + arch_defaults. *Exact*: yes (lossless repack + memory motion).
  *Effort*: ~4-8 h + the 9070 XT A/B. *Risk*: low (escape hatch; bit-exact class). *CHECK*: which of their 9
  map 1:1 onto our existing switches; ROUTE_WIN is new work.
- **#9156** (D, akapug, `--kv-grow: STRATA_KV_GROW_VRAM_FIRST=1`) — **PORT/IDEA (policy; medium)**. *What
  they fix*: `kvg_ensure` grows the elastic K/V by taking expert-cache slots and asks the driver for new VRAM
  only once the cache is at its floor — when the cache already holds every expert and the card has free VRAM
  above `--vram-reserve-mib`, each grow evicts experts (CPU computes them from then on) while that VRAM sits
  unused. Fix: free VRAM above the reserve first, cache slots only for what it does not cover; **1.26x decode
  at 252K on a 24 GB card**; the default path is unchanged except one failure path (their text cuts there).
  *Our side, grep-opened*: `--kv-grow` + `kvg_start`/`kvg_ensure`/`kvg_trim` exist with the cache-tail shape
  (generate.cpp:725, :1162-1164, :3404-3405, :6447-6487, :10136-10304; "the cache tail is taken for K/V" —
  short_reads.hpp:36; the VMM arena — expert_cache.hpp:224, vmm.hpp:2); **no VRAM-first switch** (the envs are
  STEP/FLOOR/HOLD/INIT). *Why it matters to us*: our 16 GB cards at long context are exactly where KV grow and
  the expert cache contend, and the 1.3.5/1.3.6 reserve class (12-09 §1b) is this policy's home. *CHECK
  first*: read `kvg_ensure`'s ordering — does any path already prefer driver VRAM? *Backend*: QFN host-side.
  *Exact*: yes (allocation policy). *Effort*: ~8-14 h. *Risk*: medium (VRAM accounting; the reserve
  interaction; a 16 GB-card A/B at 252K — manager §6). DRAFT.
- **#9395** (D, haraldshaw, post-plan: `Contiguous NativeDense/DFlash2 VRAM arenas and adaptive OS page-cache
  drop`) — **PORT-idea successor (rides 12-09 §2 #8 + §1b #9040)**. *What they fix*: on a 16 GiB VRAM +
  16 GiB RAM host (Qwen4 IQ3_XXS, `--mmap-experts`, `--draft dflash2 --spec 6`): `NativeDense::load`'s 490
  individual `cudaMalloc`s waste **548 MiB** to CUDA's 2 MiB physical-granule rounding (CUDA 13.5 / sm_120);
  `Dflash2Drafter::alloc` adds 45 working buffers + 2·L KV rings; plus an adaptive OS page-cache drop (the
  closed-unmerged #9093's ground, §0.2; rides the still-open #8985). *Our side, grep-opened*:
  native_dense.cpp:32-36 already prices the granule-rounded footprint ("a granule for every matrix … It
  over-prices, which is the safe side"); the contiguous-slab idea is 12-09 §1b #9040 ("check whether a slab
  helps our 16 GB cards"). *Gives us*: ~0.5 GB of VRAM back on 16 GB cards (the T4/9070 XT class) + the RAM
  relief valve. *Backend*: QFN host-side. *Exact*: yes. *Effort*: medium (~10-16 h, arena + drop-behind).
  *Risk*: medium (allocator change). *CHECK*: whether our granule pricing covers the DFlash2 buffers too.
  DRAFT, post-plan.
- **#9160** (zacharyblasczyk, `CUDA qsa_prompt_attn: Free-Half m16n8k32 radix folding`) — **NOT-APPLICABLE
  (our hardware) + data point / idea source**. *What they fix*: on G ≤ 8 GQA models (Qwen4, G=8) the INT8 TC
  `mma.sync.aligned.m16n8k32` computes 16 M-rows and rows 8..15 are dead: `prompt_attn_i8v3_kernel` (their
  default 0-ULP kernel, P2=0) hardcoded the bottom rows to 0 and allocated 16 dead accumulators — a 40-byte
  stack spill, 48 IMMA per chunk where 32 suffice; and P2=3's u8 softmax quantization clips every weight below
  1/510 (~0.002) to zero — a 0.0098-0.0194 FP64 attention error that "could shift razor-thin temp=0 logit
  margins". Fix: Free-Half radix folding — **+20 % on the default i8v3 0-ULP, 109x-152x lower error on P2=3**.
  *Our side, grep-opened*: `prompt_attn_i8v3_kernel` exists (qsa_prompt_attn.cu:1223, `launch_i8v3` :1483) but
  is **opt-in sm_80+** (`SAGUARO_PROMPT_ATTN_IMMA=1` — :2538); T4 (sm_75) and P40 (sm_61) never run it
  (sm_6x refuses — qsa_pattn.hpp:5; sm_75 takes the fp16-MMA / `SAGUARO_PROMPT_ATTN_Q4_TC` paths —
  tc_sm75.hpp:4, qsa_prompt_attn.cu:2508 #1581 on an RTX 2080 Super); a Qwen4-shape compile exists
  (qsa_prompt_attn_qwen4.cu:1). Our TC prompt attention is already documented non-bitwise with parity bounds
  (qsa_prompt_attn.hpp:16; kv_hybrid_parity.cpp:324-326 "accuracy-level, not bitwise"). *Carry*: (i) the
  tail-clipping numbers are a data point for our i8v3 error bound and a warning for any quantized-softmax
  attention at temp=0; (ii) the underfilled-MMA / dead-accumulator audit is an idea for any TC kernel we ship
  for sm_80+ users (our builds target 75+); (iii) the radix-folding pattern if we ever run sm_80+.
- **#9325** (bahooo22, `iq_kernels: STRATA_DOWN_SUB8=0 opt-out`) — **IDEA + CHECK**. *What they do*: the
  mode-7/8 down kernel sums IQ4_NL (K=40) and Q2_0 (K=20) rows on 8-lane sub-warps — **a different float order
  from the 32-lane loop** — so comparing against pre-sub-warp numbers or bisecting a perceived regression needs
  a rebuild; `STRATA_DOWN_SUB8=0` runs the 32-lane loop, unset keeps the 8-lane path bit for bit;
  `native_down_lds_kernel` takes `allow_sub8`, all ten down launches pass it; a SETTINGS.md row + register
  entry (status rollback). *Our side*: 8-lane sub-warp rows exist (12-09 §2 #9: iq_kernels.cu:1530-1708, the
  Flash-Next 2560×640 geometry; Qwen4 2048×512 gate/up at :798); **CHECK** whether our Qwen4 down path carries
  a sub-warp variant with an order difference and whether we have a rollback switch — the §2 #9 work (#8945/
  #8950, still open) is this family. *Gives us*: an env opt-out (~1-2 h) as cheap bisection insurance for the
  sub-warp down work. Their validation: an sm_86 build.
- **#9393** (larryllr, `opt-in drift-bounded greedy speculative verifier`, `STRATA_DRIFT_GUARD`) — **IDEA
  (numerics-changing opt-in)**. *What they do*: greedy spec verify accepts a draft only on exact argmax
  equality; near-tied synonyms (" The" vs " A") truncate the window even when the draft's target probability is
  high, while naive relaxation risks corrupting syntax/numbers/indentation/tool-call JSON over long horizons →
  a pure-C++17 header-only drift-bounded verifier (log-odds bound + cumulative budget + structural guards).
  *Our side*: `--draft-conf` (generate.cpp:1063) ends the window on the **draft-side** confidence product —
  not a verify-side acceptance rule; 12-09 §4a #8683 (explicit MTP confidence, `--spec-min-p`/`--mtp-conf`)
  is the adjacent carried check. A relaxed verifier changes committed tokens vs strict greedy — our exactness
  rule: kl.py-judged, never joins the exact table. *IDEA*: the bounded-relaxation + cumulative-budget shape if
  a spec-speed knob is ever wanted; default-off.
- **#9392** (larryllr, `opt-in core-anchored window-coherent expert pruning`, `STRATA_COPRUNE`) — **IDEA
  (numerics-changing opt-in, default-off)**. *What they do*: in verify windows (n ∈ [2,16]; K=8 Qwen4 /
  K=10 qwen38) singleton tail experts — one token, low routing mass — force full expert weight reads; the
  existing `STRATA_ROUTE_TAIL_SKIP` drops missed tails unconditionally (can degrade structured outputs, #5225;
  no benefit all-resident) → CoPrune: core-anchored, window-coherent pruning with weight renormalization.
  *Our side, grep-opened*: the exactness-honest rule already exists — "Every row off keeps the router's exact
  bits; a skip with no residency table is inert" (verify.cpp:2364); `turbo_skip` (TurboRoute::skip —
  native_router.hpp; expert_source.cpp:5556 "a request's dropped pick is its row's top-1 again at weight 0";
  turbo_skip.hpp:6) is our unconditional-drop analog. CoPrune's window-coherence + renorm is a refinement
  idea (renorm = numerics-changing → opt-in, kl.py-gated). IDEA only.
- **#9396** (D, haraldshaw, post-plan: `on-GPU 12 B/tok uncertainty telemetry`, `STRATA_UNCERT_GATE`) —
  **IDEA**. *What they do*: `logprobs=K` costs a synchronous [248320] FP32 row D2H (993,280 B/tok) + a CPU
  `partial_sort` per token → **+11.56 % per verify round (+4.548 ms/round)** on Qwen4 with dflash2 spec 6;
  fix: an opt-in on-GPU reduction captured inside the verify CUDA graphs returning 12 B/tok (3×fp32) to mapped
  pinned host memory. *Our side*: serve streams logprobs (server.py:8761-8788; test_logprobs.py) — the D2H
  cost class applies when clients ask logprobs on speculative decode; the graph-captured GPU-reduction pattern
  is the idea (token-level uncertainty/abstention is a product feature we do not ship). DRAFT, post-plan.
- **#9380** (korosuke3116, `q4-lite: default STRATA_Q4_ARCH_EXACT=1 on sm_89`) — **NOT-APPLICABLE (sm_89 —
  RTX 40 class, not our card) / ALREADY-HAVE (the mechanism)**. *What they do*: sm_89 ran the stock path
  unless the exact switch was set by hand → the exact tier becomes the default on sm_89 only; a pure decision
  fn (`sm89_exact_default_applies(major, minor, env)`), a user-set value always wins, one stderr line, HIP /
  no-CUDA machines do nothing. *Our side*: no `Q4_ARCH_EXACT`-style global switch (grep empty), but the
  per-arch exact-default mechanism is ALREADY-HAVE — arch_defaults.cpp tables + the `SAGUARO_GFX12_DEFAULTS=0`
  escape (:20-31, opened), the gfx1151 exact table with each switch's measured gain (:35-58). Their
  "user-wins + one line to stderr" is the pattern; our tables already apply per arch.
- **#9379** (D, MarrasFederico, `compiled router width in remote expert optimization`) — **NOT-APPLICABLE
  (shape) + audit note**. *What they fix*: the CUDA remote-expert optimization used a fixed router stride of
  10; Qwen4 (q4_lite) routes 8 → the helper reduction **can mix rows from different tokens** (silent wrong
  output); fix: read the compile-time `n_expert_used` for the stride and scratch capacity (#9373, tested on
  native Windows, two NVIDIA cards). *Our side, grep-opened*: the remote-expert code is geometry-driven —
  remote_expert_opt.cu:161-174/:204 index by `r.n_expert_` (remote_experts.cpp:152 `n_expert_ = experts`);
  the router paths pass `(int) g.n_expert` / `(int) K` everywhere (mtp.cpp:1422; verify.cpp:2389; layer.cpp:
  466-471 "the native fused router is the compiled shape's (512x10, or 256x8 for Qwen4)"); no fixed 10 found.
  *Audit note*: when touching remote-expert code, check for hardcoded router widths — their bug class is real.
- **#9335** (Joe11221, `serve: /health stops claiming images when the engine was started without --vision`) —
  **CHECK (small)**. *What they fix*: a config vision section built the picture reader; a Qwen4 start rule took
  `--vision` out of the engine's args; `/health` said `images: true`, `/v1/models` listed image input, the
  ready line said "images on" — and every picture got "this engine was started without --vision". Fix:
  `has_vision()` false when the engine's own start arguments have no `--vision`; all three surfaces agree
  (#8240/#8952 change the same method for strata-q4-lite's in-process branch). *Our side, grep-opened*:
  `/health`'s "images" derives from `svc.vision is not None` (server.py:9907, :4339, :6394) and the ready line
  from the same (:12538); engine-side reconciliation exists for some fields (:6575-6576 — an error field when
  `engine.info` says vision "off"; :12305 "OFF - pictures are refused until the vision tower loads").
  **CHECK**: when a config carries a vision section but the engine starts without vision, do all three surfaces
  agree with the engine's actual capability? Our Qwen4 has no vision (9248's evidence), so the live exposure
  is the vision engines (IK2/Hy4) — a consistency audit is owed; small.
- **#9318** (D, zacharyblasczyk, `opt-in STRATA_HC_SOA128 hardened … gr_parity & T0 verifiers`) —
  **NOT-APPLICABLE (sm_80+/sm_120 kernels — 12-09 §2 #7) + IDEA**. The family of the closed-unmerged #9069
  (§0.2). *Carry*: the **gr_parity & T0 verifier pattern** for our fused_gr exactness audit (12-09 §2 #7 still
  owed — fused_gr.cu fmaf :72-79/:97-99/:139-140 per 12-09). DRAFT.
- **#9314** (D, zacharyblasczyk, `Blackwell sm_120a/sm_121a Native mxf4nvf4 Grouped NVFP4 Decode & Verify
  Bridge`, #8939) — **NOT-APPLICABLE** (sm_120a/sm_121a).
- **#9332** (g0083, `cuda(sm_89): 5-8 col IL MMVQ table and IQ sub16/sub8 MoE paths`) — **NOT-APPLICABLE**
  (sm_89); the "IQ sub16/sub8 MoE paths" are idea-source territory for 12-09 §2 #9 (#8945/#8950, still open).
- **#9331** (g0083, `cuda: sm_89 hardware FP8 conversion for --kv fp8`) — **NOT-APPLICABLE** (sm_89; and our
  KV formats are F16/INT8/Q4/Hybrid — kv_window_parity.cpp:327 `kKvQ4`/`kKvInt8`/`kKvHybrid`, `kKvF16`
  conversation_snapshot_test.cpp:356 — there is no FP8 KV to convert).
- **#9293** (osnoser1, `cuda/dense_i8_tc: coalesced cp.async SMEM kernel for K256`, `STRATA_K256_CPASYNC`) —
  **NOT-APPLICABLE** (cp.async is sm_80+; T4 is sm_75, P40 sm_61) + idea source for the dense int8 TC family
  (our `q8_sm60.cuh:5` packed-plane read path is the older-card analog).
- **#9221** (D, Anbeeld, `Experimental KVarN (2-8 bit) KV cache and FP16 precision tail`) — **IDEA
  (experimental research direction)**. *What they offer*: opt-in KVarN symmetric 2-8 bit (`--kv
  kvarn2..kvarn8`) + a standalone FP16 Precision Tail (`--kv-tail N`) for CUDA sm_75+ on q4_lite/Qwen4; an
  experimental draft that offers to reshape the CLI/boundaries and maintain the code; follows #739 (BeeLlama
  users) with KLD data against `--kv int8`. *Our side*: KV formats F16/INT8/Q4/Hybrid (above) — `kKvQ4` covers
  4-bit KV; KVarN extends to 2-3 bit, and the **precision-tail trick (keep the recent tail FP16) is a cheap
  exactness-preserving idea for any quantized KV**. Rides the KV-format family (8960 NVFP4-G16, 9156 kv-grow).
  sm_75-compatible (a T4 could run it) — but experimental + a new format = research, not a port now.
- **#9194** (StylishSun, `DFlash2 Q4_0 GEMM: a gfx1200 row in the variant table`) — **CHECK / IDEA**. *What
  they do*: the HIP DFlash2 Q4_0 GEMM picks its kernel variant from `df2_q4_auto`; gfx12 and gfx11 share one
  row, measured on an R9700 (**gfx1201 — the sibling of our 9070 XT**): variant 31 (one warp, one row) up to
  640 rows, variant 26 above; on an RX 9060 XT (gfx1200, 128-bit memory) variant 26 is not fastest above 640
  rows → add a gfx1200 row (31 up to 3072, 42 = 2 warps × 4 rows above); **all variants are bitwise identical**
  (`dflash2_gemm_bench` checks every variant against variant 1); Flash-Next's Auto drafter and Qwen4's DFlash2
  both run this GEMM; gfx1201 unchanged. *Our side, grep-opened*: variant kernels + benches exist
  (dflash2_gemm_bench.cpp:40-56 `df2_gemm_variant(var)` with checksums — the same bit-identity pattern;
  dflash2_attn_bench.cpp:43) but **no per-arch selection table** turned up in src/core/dflash2* (the grep hits
  are the benches only). *CHECK*: does our HIP DFlash2 GEMM select a variant per arch at all, and is the
  gfx1201 (9070 XT) pick measured? Their new row is gfx1200 hardware (not ours); their R9700/gfx1201
  measurement is the sibling data point. The bit-identical-variant bench property — we already carry it.
- **#9187** (DevDock-AI, `Q4_OPT: fused router + plan bit-matches native_router_topk_logits; m8 plan in
  routing order`) — **NOT-APPLICABLE (shape) + IDEA checklist**. *What they fix*: their fused
  `route_and_plan_256x8` differed from the two-launch path it replaces: (1) `native_router.cu` is built
  `--use_fast_math` but `verify_kernels.cu` is not → the fused `expf`/divide are IEEE → expert weights ~1 ulp
  off at every row count 1..8; (2) the m8 kernel's `rank_in_grp = atomicAdd` (arrival order) vs
  `resident_plan`'s routing order (ascending) → group entry order changes run to run for 5..8 rows. Fix: move
  the fused kernels to the fast-math TU + routing order. *Our side, grep-opened*: we have **no fused
  route+plan kernel** — routing (`native_router.cu`; `--use_fast_math` except HIP gfx906 — CMakeLists.txt:120,
  :835) and planning (`resident_plan(ids, …)` — verify.cpp:2457-2462, consuming the router's ids) are separate
  launches, so the TU fast-math mismatch class cannot arise; parity guards exist (route_resident_parity.cpp,
  resident_plan_parity.cpp, native_multi_parity.cpp, turbo_skip_parity.cpp, metal/tests/route_parity.cpp
  "native_router.cu's rule, for 1..8 tokens; logits with deliberate ties"). *IDEA*: if we ever fuse
  router+plan, their two defects are the checklist (fast-math TU parity; deterministic ordering — never
  atomicAdd arrival order).
- **#9174** (Jiangshuaiye1203, `Round the elastic KV cells up to a 4-cell page`, C1-04 of #8713) — **CHECK
  (sharpens 12-09's #9036 ALREADY-HAVE)**. *What they fix*: `chunks_for()` (q4_kv_elastic.cu) computed the
  mapped physical 2 MiB chunks from the **raw cell count**, so two cell counts straddling a granule inside the
  same 4-cell page map different chunks — a grow and the trim that takes the context back disagree by one
  chunk; "the exact reversibility of #8574 and the hot-expert loss of #8399 both sit on this". Fix: the
  mapping depends only on the 4-cell page (`(cells + 3) / 4 * 4`, ≤ 3 KiB inside a 2 MiB chunk); page-aligned
  counts unchanged. *Our side*: 12-09 §5 marked the C1-04 family ALREADY-HAVE via layer.cpp:712 (page_size 4)
  / :816; this session opened layer.cpp:815-823 — `host_step_pages` rounds (`(cells + page_size - 1) /
  page_size`) on the **host** side; the **VRAM-side VMM chunk mapping** (layer.cpp:1435 "one VMM range per
  state, each pool array at a chunk boundary in it") was not verified this session. Rides §0.1's gap commit
  `5173db0965` (the HIP kv-grow maps-all-chunks-before-zeroing race) — **one CHECK covers both**: confirm our
  physical chunk mapping depends only on the page-rounded cell count. The 12-09 review's NIT-1 lesson applies:
  do not trust an ALREADY-HAVE claim past what was opened.
- **#9149** (Jiangshuaiye1203, `tests: include <initializer_list> … fixes MSVC C3312`) — **NOT-APPLICABLE
  (their test file's bare includes) + audit note**. *What they fix*: `nv8211_rule_test.cpp` uses
  `for (int cc : {60, 75, …})` with only `<cassert>`/`<cstdio>` → MSVC C3312 on the Windows/cpu preset; the
  one-line include fixes it. *Our side*: the brace-init idiom is widespread in our tree but in TUs with heavy
  includes (session_log.cpp:238/:243, conversation_file.cpp:684, conversation_state.cpp:131/:361 — opened via
  grep); the Windows source builds (1.3.5, START-SAGUARO.bat) compile them today. *Audit note*: if a future
  bare TU hits C3312, the one-line `<initializer_list>` is the fix.
- **#9141** (zacharyblasczyk, `Consolidated CUDA Tier-1 (0-ULP) / Tier-2 Performance, VRAM Reclamation &
  Serving Stack (+ #9128/#9067/#9073/#9072)`) — **IDEA (carry; no new classification)**. The successor
  consolidation of four PRs 12-09 already classified (§4c CHECK arch / §2 #1 rides / §4f NOT-APPLICABLE
  sm_80+ / §4a IDEA); the Tier-1 0-ULP / Tier-2 performance productization pattern is 12-09 §2 runner-up
  #8860's IDEA. Still open.
- **#8960** (boundary; `kv: native NVFP4-G16 KV cache (--kv nvfp4)`, carry of #7983) — **NOT-APPLICABLE
  (arch) + data point**. *What it is*: E2M1 values with UE4M3 block scales, **576 B/cell against int8's
  1056**, fused decode attention + SM80+ tensor-core prompt attention, wired through kv_stream / conversation
  snapshots / verify / CLI; the sm_120 note: **28 % slower at prefill than int8** (5316 vs 7396 tok/s at 117K)
  and 5-21 % faster at decode → it stays opt-in, int8 remains the default; the original #7983 closed for
  merge conflicts and the PR author rebased it with credit to Edgar Escoboza. *Our side*: no SM80+ card among
  ours (T4 sm_75, P40 sm_61, gfx1201, M2); our KV formats are F16/INT8/Q4/Hybrid. *Carried relation*: #8640
  Metal SF4/NVFP4 (a 12-07 runner-up, still open — §0.2). The B/cell numbers are a data point for a future
  card.
- **#9313 / #9294** (mstrent, `fused_gr_bench and native_expert_bench follow the compiled geometry` /
  `gdn harness: the fixture takes its shapes from the compiled geometry` — **test only**) — skipped per the
  plan (their test infra); the "fixture takes its shapes from the compiled geometry" pattern is one our parity
  tests already follow (qwen4_quant_exact.cpp, native_expert_parity.cpp).
- **#9350** (lij768423-svg, `Name the HC decode timing columns by their measured intervals`) — **IDEA (one
  line)**: a timing column should say which interval it measures — diagnostic honesty; our verify.cpp timing
  column names (:666-667 "k/v rope … router+ring … waitA/waitB") are the analog to audit when touching them.

### Batch 3 (26 items) — model features, spec/MTP, Metal, vision, session/serve

- **#9368** (xenonfear128, `Add split support for Qwen4-35B-A3B (q4_35b), BF16 PLE, fused GGUF, and in-file
  MTP`; supersedes the closed #7844) — **IDEA (multi-GPU Qwen4 reference) + two carried rides**. *What it
  adds*: multi-GPU **tensor-parallel** (`strata-split`, 2/4/8 GPUs, no-P2P `HOSTRING` exchange) for
  Qwen4-35B-A3B (`-DSTRATA_SPLIT_MODEL=q4_35b`), zero-copy fused GGUF tensor slicing, lossless **BF16 PLE /
  Engram host lookup**, direct loading of the **in-file `blk.40` MTP layer** (`--mtp nextn`), and concurrent
  Qwen4 system-prompt root-cache preservation. *Our side*: our multi-GPU Qwen4 is **layer-split (pipeline) +
  remote/peer experts** (generate.cpp:963+; remote_experts.cpp) — no tensor-parallel. The in-file MTP direct
  load relates to our sidecar MTP (12-09 §3b: the Dec-7 graft is ported; the sidecar switch rules are the
  carried IDEA); the BF16 PLE host lookup relates to pk2 (WIP, 12-09 §8.6); the root-cache preservation
  relates to the 12-09 §3h prompt-cache-root lesson. *Gives us*: a reference shape if multi-GPU Qwen4 ever
  becomes a need (HOSTRING without P2P is the interesting part — our peer_experts already assumes P2P where
  it matters, generate.cpp/peer_experts.cpp:145-154). *Effort*: n/a now (a TP engine is a program, not a
  port). IDEA.
- **#9362** (MarrasFederico, `Keep the Qwen4 GGUF picture budget on another setup`) — **NOT-APPLICABLE**
  (their app/setup path; our Qwen4 carries no picture input — 9248's evidence).
- **#9334** (g0083, `dflash2: prune PLE direct-IO prefetch to active choose_window width`) — **CHECK / IDEA
  (rides pk2)**. Prune the PLE direct-IO prefetch to the width the choose window actually reads (less wasted
  direct IO). *Our side*: the PLE reader is ngram.cpp/ple_reader (the Windows lock path ngram.cpp:363-379 is
  batch 1's 9216); the prefetch-hints rule is a 12-09 carry (§3o `188b6b1f0b` — skip read-ahead hints for a
  locked table, relates to pk2) and pk2 is WIP (12-09 §8.6). *CHECK*: when pk2 merges, audit the direct-IO
  prefetch width against the active window. IDEA now.
- **#9330 / #9329** (g0083, `serve: immediate elastic vision release and RAM-standby attach/detach` /
  `vision(own): RAM-resident standby mode (--standby, ATTACH/DETACH/DETACH_RESET)`) — **ALREADY-HAVE (the
  shape) / IDEA (the lifecycle)**. *Our side, grep-opened*: our serve already runs an elastic vision encoder —
  the VLENT lend at request time (server.py:4526-4578, "VLENT … sent to the engine (its VLENT line answers)"),
  idle stop ("the image encoder stops after Ns without a picture", :4619/:4633/:4647/:4657; "starts when a
  picture arrives", :4647/:12313/:12325), and the lend-refusal path (:4555). Their addition is a richer
  lifecycle: a RAM-resident **standby** mode with explicit ATTACH/DETACH/DETACH_RESET commands and immediate
  release. *IDEA*: the standby/attach vocabulary if vision engines (IK2/Hy4) become a heavier workload; the
  lend+idle-stop core we already have.
- **#9328** (g0083, `support --vram-elastic with --resident-experts via D2H backup and H2D restore`) —
  **CHECK (conflict class)**. *What they fix*: `--resident-experts` (host RAM holds the non-resident experts)
  combined with `--vram-elastic` forced a permanent 2048 MiB upfront reserve (`reader_room_reserve_mib`) and
  rejected runtime VRAM shrink/grow ("VRAM: not with the resident low-RAM mode") — on a 12 GB RTX 4070 at
  128K that locked out ~1,900 expert cache slots (4,705 vs 6,607) even with no images ever sent. Fix: keep
  100 % of the GPU expert cache during text-only turns without the reserve. *Our side, grep-opened*: both
  modes exist — `--resident-experts` (generate.cpp:781, :1456, :3719; the resident RAM mode —
  expert_source.hpp:708, work_steal.hpp:74, tier_stats.hpp:10) and `--vram-elastic` (tune_knobs.py:49; the
  elastic K/V — short_reads.hpp:36). *CHECK*: running both together on a low-RAM host, do we carry a permanent
  reserve or a rejected grow/shrink that locks out expert slots? The 1.3.6 reserve class (12-09 §1b) is this
  family; the D2H-backup/H2D-restore shape is the fix pattern. Light audit, owed.
- **#9324** (bahooo22, `q36: layer-major prompt prefill stages a layer's experts once per N chunks`) —
  **NOT-APPLICABLE (q36 is not in our tree** — roadmap only: ROADMAP-q36.md, ref/q36-notes.md; and the
  layer-major prefill path is one we do not carry — 9248's evidence) + design reference: when q36 or a
  layer-major path is pursued, their once-per-N-chunks staging is the design source, and 9248's active-range
  check comes with it.
- **#9311** (radbrad86, `native FITQ 1.0 CUDA engine with prefill/decode breakthroughs and sm_86 auto-probe`)
  — **NOT-APPLICABLE (a new quant format and engine we do not ship**; the sm_86 auto-probe is not our card) +
  **watch**: FITQ is the base of 9326's FITQ kernels (batch 1 — its two FITQ-independent commits are the
  carry-outs) and of 9310's author line; if FITQ gains traction upstream (a format competing with our Unsloth
  UD ladder), revisit then.
- **#9310** (radbrad86, `VRAM-resident sidecar PEFT Multi-LoRA, chaining, and Qwen4 GDN permutation (CUDA)`)
  — **IDEA (product feature; carries 12-09's #9065)**. *What it does*: load multiple HF PEFT LoRA adapters
  into VRAM and switch/disable/stack them **per request** (`lora=omp:1.0,ompv3:0.8`) — no weight merging, no
  restarts, **no CUDA-graph recapture**; bit-identical to stock with zero overhead when none is active. *Our
  side, grep-opened*: our LoRA is **loop-adapter-internal** (loop_adapter.hpp:7-8 pre-folded per-pass core
  LoRAs — GDN qkv/z/a/b/out, QSA q/k/v/o, MoE router gate, shared-expert gate/up/down; `loop_lora_add` :246-
  252) — the lp1-loop-adapter family, not a PEFT serving feature; there is no `--lora` adapter path (12-09
  runner-up #9065 `--lora`/`--lora-scaled` was "new for QFN; relevant to our lp1-loop-adapter work"). Their
  **Qwen4 GDN permutation** trick is an idea for the loop-adapter's GDN LoRA path (our Qwen4 carries GDN
  state — conversation_state.cpp:131 `c.gdn`). *Gives us*: per-request multi-adapter serving if a LoRA
  workload ever appears; the no-recapture sidecar shape is the engineering pearl. IDEA; effort n/a now.
- **#9309** (D, scottbommarito, `Serve one model with CUDA and HIP replicas`) — **IDEA**. One model served by
  CUDA **and** HIP replicas on one host. *Our side*: our hosts are single-backend (the T4/P40 CUDA boxes, the
  9070 XT HIP box, the M2); serve is one engine per process. The 12-09 §3g `226809ffb5` (replica routing by
  capacity + observed speed) is the adjacent IDEA. DRAFT. IDEA if a mixed-backend host ever exists.
- **#9299** (ztepsa, `Metal: a resident model gives the host code's unused device weight copies back at the
  end of the start`) — **CHECK (M2-relevant)**. *What they fix*: when the Metal engine keeps a model
  resident, the shared host code has already uploaded device copies for its CUDA-shaped kernels — the expert
  cache filled from the profile (all 10,240 slots, #8127), the pack's dense pool, the native head — and the
  Metal window never reads them; the streaming path gives them back (`stream_arena` →
  `purge_device_allocations`), the resident path keeps them for the engine's life (M1 Pro 32 GB, Qwen4
  IQ3_XXS, 64K, `STRATA_METAL_STREAM=0`). *Our side*: our Metal engine is a separate implementation
  (engines/qfn/metal — 12-09 §3n); **CHECK**: does our resident Metal path upload device weight copies the
  Metal window never reads (expert cache / dense pool / native head)? On a Mac's **unified memory** an unused
  "device" copy is wasted RAM directly — the M2 exposure is sharper than a discrete card's. Audit metal/
  setup_host + the weights path; the purge-at-end-of-start pattern is the fix.
- **#9297** (ztepsa, `Metal: run the GSQ-RCO IQ3_XXS Qwen4 GGUF on the Mac (IQ2_XXS / IQ2_XS / IQ2_S down
  experts)`) — **ALREADY-HAVE (the formats) / NOT-APPLICABLE (their catalog build)**. *Our side, grep-opened*:
  our Metal expert parity covers the IQ2/IQ3 down formats — metal/tests/expert_parity.cpp:52 runs
  `ref::IQ3_XXS, ref::IQ2_XXS, ref::IQ2_XS, ref::IQ2_S, ref::IQ3_S` (plus Q2_0, Q4_K, Q5_K, Q6_K, Q8_0,
  IQ4_NL, IQ4_XS, Q5_1, the trellis types) at both N_FF and N_EMBD widths (:344). The GSQ-RCO *builds* are
  their Control catalog (12-09 §3c: NOT-APPLICABLE — we ship the Unsloth UD quants). Their Mac run of a
  catalog pack is a data point that the formats run on Metal; ours already parity-test them.
- **#9286** (rcmorano, `PHOTON v3 post-L2 prefill compression for q4_lite (opt-in --photon)`) — **IDEA (big
  prize, two gates)**. *What it does*: Fujitsu PHOTON v3's post-L2 prefill compression, ported from the nefon
  engine, opt-in `--photon <adapter.hfp>`: prompts ≥ 8192 fresh tokens run L0-L2 **exact**, sweep the middle
  at 1/8 rate (C=8 chunker + coarse GDN/QSA), and keep the last 1024 tokens exact so decode starts from an
  exact state. Measured (q4_lite GSQ-IQ3_XXS, 1x V100-class, cold, 32k): **~3050 → ~7065 tok/s (~2.3x)**;
  crossover ~6-8k tokens (hence the 8192 gate). *Why not a port*: (i) the **middle is approximate** —
  numerics-changing, our rule is kl.py-judged and never joins the exact table; (ii) `adapter.hfp` is an
  **external trained artifact** "ported from the nefon engine" — its license is not established MIT like
  Strata's (our NOTICE credit does not cover it; a dependency + license check comes first); (iii) the coarse
  GDN/QSA sweep assumes their q4_lite kernels (ours exist — GDN: native_gdn.cu/gdn_chunk; QSA:
  qsa_prompt_attn.cu — but the re-implementation is real). *Gives us*: a ~2.3x long-prompt prefill class for
  agent workloads (our TTFT pain is exactly this family — 9248's 29 s TTFT, 9363's 48-49 s cold). IDEA,
  gated on (i)+(ii); revisit if PHOTON's license clears and Ken wants an approximate-prefill tier (the
  12-09 §2 runner-up #8860 Tier-2 pattern is the honest shape: a performance tier, labelled, never in the
  exact table).
- **#9266** (yuripourre, `Qwen4 .strata tiers read pictures on AMD (HIP): CPU reader under 24GB`) —
  **NOT-APPLICABLE** (their .strata tiers + picture reading; our Qwen4 carries no picture input — 9248's
  evidence) + data point: a **CPU picture reader under 24 GB on HIP** (if Qwen4 pictures ever matter on the
  9070 XT's 16 GB, a CPU reader is the shape).
- **#9260** (EnMerovingi, `metal: optimize M1-M4 / M1 Ultra decode and prefill paths`) — **PORT-idea /
  carried-adjacent (M2 is in scope; large)**. *Their numbers (Apple M1 Ultra, Qwen4-35B-A3B-UD-Q6_K_XL,
  q4_lite, `STRATA_METAL_F16=1`, **parity bit-exact**)*: decode (MTP `--spec 2`) **75.49 → 96.35-98.45 tok/s
  (+28-30 %**, window T2 GPU 17.45 → 14.71 ms); prefill 2047 tok **1066.6 → 1420 tok/s GPU (+33 %**, chunk
  wall +56 %); 4095 tok 2 chunks 3699 → 3025 ms (+22 %); **long-context QSA score (pos0=30000) 11.26 →
  1.48 ms (7.6x)**. "Improves Metal decode and prefill throughput on non-M5" — **M1-M4 includes our M2**.
  *Our side*: our Metal engine is a separate implementation (engines/qfn/metal — 12-09 §3n); the 12-07 Metal
  decode series (#8201/#8200/#8199/#8193/#8191/#8190) is the carried runner-up this joins; our Metal QSA
  prompt attention is stubbed (metal/src/engine/stubs.cpp:306 `qsa_prompt_attn_batch` → missing) — their 7.6x
  long-context QSA-score fix is the standout for a Mac running long contexts. *Gives us*: a bit-exact Metal
  decode/prefill speed class on the M2 — but it is a re-implementation across their Metal kernels, not a
  patch. *Effort*: large (the 12-07 series' size class). *Risk*: medium (Metal kernel work; parity gates
  exist). **Carry with the 12-07 Metal series; the M2 pass is the manager's (§6).**
- **#9258** (D, ddm187, `Reuse packed global K/V history across Inkling CUDA prefill query blocks`) —
  **CHECK (IK2) / IDEA**. *What they fix*: Inkling's generic CUDA global-attention path repacks each
  completed history tile for successive 256-row query blocks; packing each 2,048-position tile once raised
  median 32K prefill **1331.5 → 1392.1 tok/s (+4.55 %)** on one GB10 (option defaults off; continues #7033,
  closes #7031). *Our side*: we run **Inkling-2** (IK2, `src/*` — a different codebase from their Inkling
  engine, the q4lite-lineage split). *CHECK*: does our IK2 prefill's global-attention path repack history
  tiles per query block? The +4.55 % is modest and their measurement is a GB10 (not our card); the audit is
  owed when IK2 prefill is next touched. DRAFT.
- **#9244** (areslp, `Native token-mask constrained decoding with speculative MKN support`) — **CHECK /
  IDEA (feature gap; check the C1 port first)**. *What they do*: `response_format` (json_object/json_schema)
  is enforced **at the HTTP boundary only** — no token-level constraint inside the native sampler — so strict
  schemas still get valid-JSON-but-missing-keys answers, forcing 502 retries. With optional `llguidance`
  installed and the engine advertising `token_mask=2`, they enforce JSON Schema grammars **token-by-token on
  the device before sampling**, keeping multi-token speculative verification (`--spec`/MKN) active, for text
  (GEN) and vision (GENI). *Our side, grep-opened*: we are exactly in their "before" state — the schema is
  put in the prompt and the answer held/validated at the boundary (frontend.py:608-615 "the model is told to
  answer in JSON, with the schema"; server.py:8548-8550 "the answer is held and its JSON sent alone at the
  end (Strata #762)"; response_schema.py:130-132 validation; ds41_encoding.py:633-634; tests test_tools.py:
  248-311, test_responses_schema.py). *CHECK first*: what **q1-port-strata-c1-drafting** took (12-07 top 10
  "C1 structured-output drafting") — if C1 covers structured-output enforcement, the gap is narrower. *Gives
  us*: real schema enforcement (no 502 retries) with spec verify intact. *Effort*: large (an external dep —
  llguidance — plus an engine `token_mask` contract); *risk*: medium (a sampling constraint changes
  outputs — exact by construction if the mask is honoured, but it needs its own gate). IDEA/CHECK.
- **#9233** (shoobham84, `Allow --ram-budget-mib through Qwen4 strata_engine_args`) — **NOT-APPLICABLE**
  (their app's arg passthrough; no `--ram-budget-mib` in our tree — grep empty — and our RAM-side knobs are
  `SAGUARO_KV_HOST_MIB` (layer.cpp:806-813), `--resident-budget-gib` (tier_stats.hpp:10) and
  `--vram-reserve-mib` (the 1.3.6 class, 12-09 §1b)).
- **#9190** (D, MarrasFederico, `Report fatal MTP launch failures as service errors`) — **IDEA (carries
  12-09 §4a #8610)**: a fatal MTP launch failure should surface as a service error, not a silent downgrade;
  #8610 (report model and sidecar dimensions on an MTP mismatch) is the carried sibling. Our MTP: mtp.cpp
  (the bind/launch path generate.cpp:11942-11947); the error-surfacing rule applies to our serve's engine
  start. DRAFT.
- **#9188** (D, VitalyAnkh, `keep tree verify windows eager when SpecMoEOff++ hybrid MoE is active`) —
  **NOT-APPLICABLE** (SpecMoEOff++ is not in our tree — grep empty; it is their hybrid-MoE spec feature, the
  same family as §0.1's gap commit `29529a2243` gating its PleTable batch build). DRAFT.
- **#9175** (Jiangshuaiye1203, `Say why a batched slot reports drafts 0 0`, C1-15) — **IDEA (carries 12-09
  §4g #9046)**: the same diagnostic family — when a batched slot reports `drafts 0 0`, say why. Carried, not
  re-classified.
- **#9164** (D, yidinghan, `wire host lookup and warm-up in q4_serve_batch solo path`) — **IDEA / check**
  (serve batch solo path: host lookup + warm-up wiring; our solo/slot path is test_slot_solo.py + the batch
  drivers — audit when the serve batch path is next touched). DRAFT.
- **#9147** (MarrasFederico, `Forward the requested initial KV cells to the CUDA Qwen4 host`) — **CHECK
  (light)**. *Our side, grep-opened*: our initial-KV-cells knob is the env `SAGUARO_KV_GROW_INIT`
  (generate.cpp:6462) — a start-time env, not a serve-forwarded requested value. If a client/serve should
  request per-conversation initial cells, the env-only shape is the gap; light audit with 9156's kv-grow
  policy work.
- **#9146** (MarrasFederico, `Count decoding batch slots in Prometheus metrics`) — **CHECK / IDEA (light)**.
  *Our side, grep-opened*: we have `/metrics` (server.py:4145 — "/health, /metrics: the model's display
  name"; the metrics surface exists). *CHECK*: does our /metrics count decoding batch slots? A counter
  addition if not; pairs with 9175's diagnostic rule.
- **#9143** (D, sakuumomo, `session-file v3: incremental append saves under --session-save-append`) —
  **IDEA / CHECK**. *Our side*: no incremental-append session saves (grep empty); our session file writes
  whole (conversation_file.cpp; turn_save_test.cpp — the turn-save path). *Gives us*: bounded save cost on
  long sessions if our session-file churn is ever a cost; CHECK when session files are next touched. DRAFT.
- **#9142** (sakuumomo, `session files: format v2 with per-stage save/restore under --layer-split`) —
  **ALREADY-HAVE**. *Our side, grep-opened*: our session-file format is **already v2 with the layer-split
  stages** — conversation_file.cpp:50 `constexpr uint32_t kVersionSplit = 2; // v1's payload + the later
  layer-split stages'`, the stage-count guard at :882 ("saved with N+1 layer-split stages, this runtime has
  …"), session_log.cpp:918, conversation_validation_test.cpp:137-138 (layer-split live state + checkpoint
  rejected before writes), conversation_file_test.cpp:298-329 (the v2 format + "layer-split images are not
  written"). Their v2 is our kVersionSplit=2; 9143's v3 append is the evolution (above).

### Batch 4 (20 items) — the SYCL group, multi-GPU selection, the boundary loop-adapter pair, misc serve

- **The SYCL BMG series — 9217, 9210, 9199, 9183, 9182, 9180 (xiangyuT; B70/Intel BMG, UD-Q4_K_XL on
  Qwen4 GGUF): 9217** batch opt-in expert prefill (4-8 % lower Auto TTFT), **9210** fused resident HC/QSA/GDN
  (15-16 % lower TPOT), **9199** batch resident MoE (10-11 % lower TPOT), **9183** preview resident opts
  (37-48 % lower TTFT, 24-27 % lower TPOT), **9182** fix causal block attention in the SYCL Qwen4 DFlash2
  drafter, **9180** keep resident experts during SYCL prefill (35-47 % lower TTFT) — **NOT-APPLICABLE as a
  group** (Intel SYCL / Arc BMG / B70 — we do not run Intel; 12-09 §6). Two notes: **9182** is a *correctness*
  fix in the causal-block attention of a Qwen4 DFlash2 drafter — the same kernel family as 12-09 §2 #1's
  `086fbb763c` ("defaults causal attention"), so when Qwen4 DFlash2 is ported, a causal-block-attention
  audit is on the checklist; **9183/9180**'s "resident experts kept during prefill" is the same idea as our
  `SAGUARO_MMQ_DIRECT` (the prompt MMQ reads resident experts in their cache slots — nv_defaults.cpp:52,
  moe_mmq.hpp:168-187, ALREADY-HAVE on our side). 9215 (the TUI twin) is in batch 5's skip group.
- **#9358** (MarrasFederico, `Honor model geometry in the SYCL source build`) — **NOT-APPLICABLE** (SYCL).
- **#9261** (sruggier, `SYCL teardown destructors: catch in the body, and report what was caught`) —
  **NOT-APPLICABLE** (SYCL). *Pattern note*: a teardown destructor that catches in the body and reports what
  it caught — the same hygiene family as our 1.3.6 thread-join work (12-09 §2 #10, #8847 still open).
- **#9223** (mmundy3832, `sycl: batch host paths service the doorbell graph per-window (ar_on), port of
  7ef55e195`, #7907) — **NOT-APPLICABLE** (SYCL doorbell graphs). *Our side*: we have our own doorbell
  (layer.cpp:485 "moe_route: the doorbell handoff copy failed") — the per-window servicing pattern is an idea
  source if our doorbell path ever batches host services.
- **#9189** (D, MarrasFederico, `Recognize the Intel Arc A750E in Linux SYCL setup`) — **NOT-APPLICABLE**
  (Intel). DRAFT.
- **#9196** (D, mercant1982, `Link absent NVFP4 fallback when CUDA native experts are disabled`) —
  **NOT-APPLICABLE** (an NVFP4 fallback link fix; we ship no NVFP4 — the 8960/9314 family). DRAFT.
- **#9339** (larryllr, `opt-in core-protected causal working-set and residency routing (STRATA_ECHOROUTE)`)
  — **IDEA** (the larryllr trio's third: core-protected causal working-set + residency routing — the same
  exactness-honesty opt-in family as 9392/9393 above; default-off, residency policy. IDEA only).
- **#9198** (scottbommarito, `Fix shape-engine selection on mixed-GPU PCs`) — **CHECK / IDEA (multi-GPU
  selection family)**. *What they fix*: engine selection by GPU *shape* on mixed-GPU PCs. *Our side*: this is
  the family of 12-09 §1a `4c896a10e4` (#8520/#8209 — pick the CUDA build by the cards that run the model —
  IDEA/check) and #9043 (C1-12 — run strata-q4-lite on the Main card — check); our multi-GPU paths pick by
  index/role (remote_experts.cpp:78-80/:145-146 primary-vs-helper; generate.cpp:4032-4039). *CHECK*: on a
  mixed-GPU host, does our engine/build selection consider the card's shape (arch) and not just the index?
  Light audit with the 9240 drafter-device work (batch 1).
- **#9208** (D, Tonystarkw12, `Opt-in NVIDIA GPU-occupancy guard for lazy model wake-up`) — **IDEA**. *Our
  side, grep-opened*: we have idle unload (serve/test_response_jobs.py:83 "foreground and background
  responses resume after idle unload") — a wake path exists. *Gives us*: an occupancy guard before waking a
  lazily-unloaded model (another process may hold the card). IDEA; DRAFT; opt-in.
- **#9203** (MarrasFederico, `Warn when standalone Qwen4 drops a conversation cache budget`) — **IDEA
  (diagnostic)**. The sibling of this window's 9255 ("say why a resident conversation is not reused"): a
  dropped conversation-cache budget should warn, not pass silently. Our conversation cache:
  engines/qfn/src/core/conversation_cache.hpp (+ conv_cache_test.cpp); the warning rule lands with the 9262
  serve-reuse port's logging (batch 1).
- **#9213** (D, MarrasFederico, `Explain failed NVIDIA GPU queries in source setup`) — **IDEA (setup
  diagnostics)**: a failed GPU query during source setup should explain itself — our Windows/source setup
  diagnostics family (12-09 §1d). DRAFT.
- **#9232** (MarrasFederico, `Check GGUF expert layouts before packing`) — **IDEA / check**: validate a
  GGUF's expert layouts *before* packing (fail early, not at load). *Our side*: our pack tools (tools/ —
  dflash2_pack.py, the make_tiny_model family) + the loader's layout checks; a pre-pack validation pass is
  the pattern. Light.
- **#9250** (LoniKarmon, `strata --help: escape the % in the --deterministic line`, #7754) —
  **NOT-APPLICABLE** (their app's help text formatting).
- **#9095 / #9094** (boundary; the loop-adapter pair — `reduce prefill memory for two-pass and dual-coda loop
  adapters` / `reuse the loop adapter's prefill cuBLAS handle to save 32 MiB on RTX 3080 Ti`) —
  **NOT-APPLICABLE (Loop — 12-09 §6: "a model feature we do not run"; our lp1-loop-adapter branch is
  separate WIP)** + revisit note: both are measured on Qwen3.8-Flash-Next IQ3_S with the loop adapter
  enabled — 9095 drops a pass-0 residual buffer two-pass/dual-coda adapters do not need (40 KiB/token; 120 MiB
  at 3,072 tokens; prefill loan 1,784 → 1,723 slots; prompt 1548 → 1687 tok/s **but decode 66.9 → 58.0** —
  mixed, whole-request table cuts off), 9094 borrows the prefill `Prefill::Gemm` cuBLAS handle for the
  adapter's looped prefill calls (32 MiB; resident VRAM 11,843 → 11,811 MiB; expert cache 2,438 → 2,442
  slots; follows #7673's discard-the-return-value fix, #8549's stride). **If lp1-loop-adapter lands**, both
  become relevant to our loop_adapter path (loop_adapter.hpp — the core/coda LoRA structure 9095's "two-pass
  and dual-coda" names); until then, not ours.

### Batch 5 (33 items) — the skip group: GUI, TUI, Docs, Docker/Other, CI/test — one line each per the plan

**GUI (12).** *All NOT-APPLICABLE (their desktop app's web/GUI layer; we have no such app — one line each,
the only cross-references worth keeping noted inline):*
**#9357** (system env for visual browser launches — AppImage/Chrome-wrapper env), **#9356** (keep Python
bytecode out of the signed macOS app — `__pycache__` invalidating a signed bundle), **#9351** (Monitor tab
context fill `520k / 512K` — one scale; a display fix), **#9348** (stream idle timeout for custom coding
providers — a long cold prefill timing out; their app's HTTP client), **#9287** (context meter accurate after
/compact — status-frame local/zero-limit), **#9278** (context window for custom API models that don't report
one), **#9254** (tuning status when measurement resumes — wait-event staleness), **#9242** (German function
words ignored in skill matching — English-only stopwords), **#9230** (wrap single-line code blocks — long
URL/command/JSON in a one-line fence), **#9229** (chats waiting on ask_user_question shown in "Waiting for
you"), **#9200** (Swedish localization), **#9138** (HTTP 400 when a load request omits args.model — was a
202). **One idea rides**: #9348's stream idle timeout is the *serve-side* family of our 9262 TTFT work
(batch 1 — a cold prefill of 48-49 s at 262K outruns a client's idle timeout); if 9262's port lands, a
serve-side keepalive/timeout story comes with it.

**TUI (11).** *All NOT-APPLICABLE (their terminal launcher's control layer; one line each):*
**#9384** (advertise image input in generated OpenCode settings — `capabilities.input` was `["text"]`),
**#9376** (keep MTP for custom Qwen4 GGUF launches — a saved `qwen4_mtp` key dropped on name/filename
mismatch), **#9370** (Qwen4 `--prefill auto` on NVIDIA under Linux — **Draft, explicitly waiting on #9280's
scope decision first; not ready**), **#9343** (check the selected engine before offering Qwen4 GSQ-RCO builds
— newest-installed vs rollback-pinned engine), **#9327** (keep the vision reader for renamed Qwen4 models —
a renamed `.strata` file losing an adopted reader), **#9321** (honor Qwen4 VRAM reserve choices —
`--vram-reserve-mib 8192` rejected by the launcher while `--set vram-reserve-mib=8192` worked; their
launcher's arg plumbing, the sibling of 9233's app-passthrough class), **#9319** (honor Qwen3.6 KV cache
options — `--kv int8`/`q4_0` accepted but omitted from engine args), **#9306** (launch eight AtomicChat
Qwen4 Uncensored GGUF quants on CUDA — two-shard GGUF recognition), **#9275** (preserve GPU backend selection
during model setup — closes #9274; mixed AMD/NVIDIA host: `--backend amd` selected HIP but the model-setup
subprocess didn't inherit it — the multi-GPU/backend-selection family of 9198, batch 4), **#9246** (Unsloth
UD-Q4_K_M as a pickable Qwen4 build at the pinned revision `85a51187` — catalog), **#9215** (keep explicit
Qwen4 DFlash 2 packs on SYCL BMG — the TUI twin of the SYCL group in batch 4).

**Docs (2).** **NOT-APPLICABLE**: **#9361** (document Qwen4 DFlash2 in the Terminal launch guide — the
launcher can fetch a DFlash2 pack for Qwen4 too, guide said Qwen3.8-only), **#9176** (explain Inkling effort
`none` when tools are available — docs said it skips all thinking; the model still produces thinking tokens).

**Docker/Other (3).** *NOT-APPLICABLE per the plan's Docker skip:* **#9382** (lazy model loading + idle
unload env vars in the Docker entrypoint — the serve knobs exist in ours: idle unload
serve/test_response_jobs.py:83, 9208's guard is the batch-4 IDEA), **#9336** (Dockerfile.src: build the
engine with an `$ORIGIN` RPATH so packaging accepts it — a RUNPATH into the build machine's CUDA folder
breaking packaging), **#9304** (add an RX 6000 gfx103x Docker image flavor — publishing scripts don't expose
the existing gfx1030/gfx1031 package).

**CI/test hygiene (5).** *NOT-APPLICABLE to the engine (their repo's test/CI plumbing), two carry notes:*
**#9192** (isolate Qwen4 install test engine state — a fixture left `setup.SHAPE_ENGINE` set to Q4 Lite in a
shared Python process), **#9181** (read the tester README inputs as UTF-8 — a locale-dependent read),
**#9162** (reduce device memory use in the W16 parity test — two 4,068,474,880-byte device outputs before
the first projection, reproduced `FAIL: Y1…`; their test's allocation shape), **#9161** (bound the HY4
grouped decode test by its allocated weight slots — a null-index subtest asked for 20 groups on an 8-matrix
API), **#9150** (intake: scan PRs on a schedule instead of `pull_request_target` — GitHub blocks that event
on public repos by default; *their intake workflow — the same event class our own CI would hit; if we ever
fork intake, the schedule-scan pattern is the fix*).

**Count check**: 12 GUI + 11 TUI + 2 Docs + 3 Docker/Other + 5 CI/test = 33. All skip-group; none promoted.

### Batch 6 (17 benchmark reports + 1 mis-tagged engine PR) — §7 data points for our cards

**Count note**: the plan budgets "18 Benchmark" items; the window actually holds **17 `[Benchmark]`-tagged**
PRs plus **#9152**, which is tagged `[Engine]` (a VRAM-class allow-list change) and is classified here as
engine. 12-07/12-09 benchmark classification carried forward unchanged for everything not on one of our card
classes.

- **#9289** (yangxingchen628, `RX 9070 XT Windows HIP Qwen4 256K cold/warm`) — **OUR CARD (gfx1201), the
  window's single most relevant data point**. One RX 9070 XT (16 GB), Windows HIP, Strata q4-lite 0.1.76,
  custom Qwen4-35B-A3B **Q4_K_M**, **FP16 KV**, **262,144-token context**, cold/warm reported. *Reads as*:
  256K on a 16 GB RDNA4 card is a working configuration on Windows HIP with q4-lite 0.1.76 — the same engine
  vintage as our tree's Metal/CUDA builds; complements the existing Windows IQ3_XXS report. *For us*: the
  9070 XT HIP box's 256K story (9262's TTFT pain is measured at exactly this context class — batch 1); if the
  9070 XT ever runs a 256K agent workload, this is the reference run. Feeds §6's 9070 XT checks.
- **#9236** (JernHenrik, `GTX 1070 8 GB, Qwen4 GSQ-RCO-IQ3_XXS: 60.8/58.6/54.0 tok/s decode (standard x3),
  Pascal cc 6.1 + IQ split findings`) — **OUR CARD CLASS (sm_61, the P40)**. Pascal cc 6.1 runs Qwen4
  IQ3_XXS with an MTP drafter at ~54-61 tok/s decode (Strata 0.2.29 / q4_lite 0.1.77, CUDA 12, Windows 11,
  48 GB RAM) — **the "IQ kernels need sm_70+" assumption (12-09 §4d) is falsified for this stack**: IQ3_XXS
  decodes on sm_61. The "IQ split findings" (title) are the detail to read when the P40's IQ path is next
  exercised. *For us*: the P40's Qwen4 IQ3 class is alive upstream; our P40's own config (12-09 §4d's
  sm_61 findings) predates it — cross-check when the P40 card is touched.
- **#9202** (StylishSun, `RX 9060 XT 16 GB (gfx1200), Windows / Qwen3.8-Flash-Next IQ3_S / standard-v1,
  default and custom track`) — **SIBLING CARD (gfx1200, same RDNA4 family as our 9070 XT gfx1201)**. Two
  standard-v1 runs (protocol `strata-qwen38-thinking-v1-draft.1`, draft) — default vs custom track. *For us*:
  the gfx12 sibling's numbers; relevant to 9169/9165's gfx12 default-stack work (batch 2 — those are about
  *our* RDNA4 defaults, and their Windows default-track run is the reference for what "default" gets on the
  family). Feeds §6.
- **#9154** (olayying, `RTX 2080 Ti 22 GB (sm_75) / Qwen4-35B-A3B-Balanced: stock vs Engine B + checkpoint
  + lookup`) — **OUR CARD CLASS (sm_75, the T4's arch)**. Modded 22 GB 2080 Ti (`sm_75`, 68 SMs) running
  Qwen4-35B-A3B-Balanced tier + PLE-Q8_0 + MTP-ptq, stock vs Engine B + checkpoint + lookup variants.
  *For us*: the T4 is sm_75 but 16 GB/low-power — the 22 GB modded card is the same instruction class with
  40 % more VRAM; the stock-vs-engine deltas are the data point when our T4's engine path is compared. Pairs
  with **#9152** (below).
- **#9152** (olayying, `[Engine]` mis-tagged as benchmark in the plan's count: `q4_bw: allow modded 22 GB RTX
  2080 Ti in TuringRtx20Class`) — **IDEA / check (VRAM-class allow-list)**. Their engine change: modded 22 GB
  cards (22,528 MiB reported) fail a `vram <= 13 * kGiB` check in `q4_bw.cpp`'s TuringRtx20Class and are
  rejected; the PR widens the class. *This is the engine-side answer to 12-09 §4d's #9046 check* ("22 GB
  2080 Ti TuringRtx20Class — check our class lists"): upstream *is* changing the class check. *CHECK*: our
  VRAM-class lists (the 12-09 §4d open question) — if we ever see a modded-VRAM card (or a 24 GB card in a
  13 GiB class), the allow-list is the fix pattern; not urgent for T4/P40/9070 XT.
- **#9300** (ztepsa, `Apple M1 Pro 32 GB / Qwen4 GSQ-RCO IQ3_XXS on Metal: standard-v1 + community suites,
  two source builds`) — **OUR CARD FAMILY (Metal, the M2)**. The first Apple M report among community
  benchmarks: M1 Pro 32 GB/16-core GPU, IQ3_XXS, 64K, MTP 2, two source builds. *For us*: the M2's baseline
  reference for the 9260 Metal optimization port (batch 3) and the 9299 resident-copies check (batch 3);
  same author as both. Feeds §6's M2 check.
- **#9219** (liyixuan2369, `2x RTX 3080 20 GB on a P620: engine 0.1.69 vs 0.1.72, and decode has two modes
  under MTP`) — **FINDING (multi-GPU, engine-version)**. Two modified 20 GB RTX 3080s (sm_86, `PHB`
  topology, **no NVLink**), Threadripper PRO 5955WX, 125 GiB RAM: engine 0.1.69 against 0.1.72, and the
  headline finding — **decode has two modes under MTP**. *For us*: the "two modes under MTP" is a diagnostic
  pearl for our MTP paths (mtp.cpp; the 9190 error-surfacing IDEA, batch 3) — if a mode flip ever shows up
  in our decode timings, this report is where upstream documented it first; the no-NVLink PHB topology is the
  shape of our T4/P40 pair (no P2P between them).
- **#9337** (Joe11221, `RTX 2080 Ti + 2x RTX 3060 + Tesla V100: Qwen4 UD-Q6_K_XL and Qwen3.8-Flash-Next
  UD-IQ4_XS, standard runs included`) — **DATA POINT (4-card layer split, mixed arch)**. 4-card layer split
  (2080 Ti + 2×3060 + V100, PCIe Gen3 x8, source build 0.2.27), both models, standard + custom parts.
  *For us*: the mixed-arch layer-split data point — our own multi-card hosts split layers across T4/P40
  (same-arch); a mixed-arch split is not a config we run, but the report is the reference for PCIe-Gen3-x8
  hand-off costs (the 9276 hand-off-sizing family, batch 1).
- **#9315** (oelmer, `RTX 3080 / Qwen4 UD-Q4_K_XL (standard-v1 draft pilot)`) — **DATA POINT**. RTX 3080
  10 GB (Ryzen 7 5800X3D, 62.7 GiB RAM, CachyOS 7.3.8, CUDA 13.0), Strata 0.2.28 / engine 0.1.76, standard-
  v1 draft pilot. *For us*: a 10 GB card's UD-Q4_K_XL fit story — the sub-12 GB VRAM class where 9328's
  resident+elastic conflict (batch 3 CHECK) bites hardest.
- **#9259** (chouxibdev-stack, `RTX A5000 Laptop 16 GB, Qwen4 IQ3_XXS: 95.5 tok/s decode, 2,382 tok/s 16K
  prefill, 71.3 % agent cache hits`) — **DATA POINT (16 GB laptop, native-experts pack)**. IQ3_XXS through a
  native-experts pack: 95.5 tok/s decode, 2,382 tok/s 16K prefill, **71.3 % agent cache hits**. *For us*: the
  agent-cache-hit number is the workload-class datum (agent workloads reuse prefixes — the 9262/9277/9255/
  9153 reuse family, batches 1/3, exists because this is real); 16 GB is our card class (T4 16 GB, 9070 XT
  16 GB).
- **#9243** (DanoxUnlimited, `RTX 4080 SUPER 16 GB / Qwen4: eight quants compared (tasks, long context to
  1M, probe, speed)`) — **DATA POINT (quant selection)**. Eight quants on one 4080 SUPER, tasks + long
  context to 1M + probe + speed, release 0.2.29. *For us*: the quant-ladder reference (quality-vs-VRAM
  across eight points incl. the 1M-context edge) when a quant choice is next made for our cards; the 1M
  number is the context ceiling class.
- **#9228** (lilamaris, `RTX 4070 Ti SUPER / Qwen4 UD-Q4_K_XL / Docker CUDA 12 at 64K`) — **DATA POINT**.
  65,536-token serving, engine 0.1.75.1 in Docker on Debian 13.8: median short-chat decode 168.2 tok/s,
  0.18 s TTFT-class (the snippet cuts at "0.18"). *For us*: the 64K serving baseline on a 16 GB Ampere card —
  the Docker-skip group's only quantitative survivor; the TTFT datum pairs with 9262's.
- **#9220** (JernHenrik, `2x RTX 5070 Ti, Qwen4 IQ3_XXS replicas: 570 tok/s (4 on 2 slots, best 636), up to
  714 tok/s in real two-agent work`) — **DATA POINT (replica serving)**. Two 5070 Ti 16 GB, one engine per
  card behind one port (replicas): 570 tok/s standard (4 on 2 slots, best 636), up to 714 tok/s in real
  two-agent work. *For us*: the replica-throughput shape for a two-card host — our T4/P40 pair is the same
  "one engine per card" topology (they're not identical cards, but the replica pattern is the 9309 CUDA+HIP
  IDEA's concrete instance, batch 3).
- **#9269** (page1, `RTX 3090 / Qwen3.8-Flash-Next / IQ3_S / strata-qwen38-thinking-v1-draft.1`) — **DATA
  POINT**. One standard-v1 run on an RTX 3090 (Windows 11), source build of main at `7db50583b` — **our
  snapshot commit**. *For us*: the baseline run on our exact upstream snapshot for the Flash-Next thinking
  protocol.
- **#9371** (11zhouxuan, `Qwen4-35B-A3B on one RX 7900 XTX (Windows/HIP) + build recipe`) — **DATA POINT
  (RDNA3 sibling)**. Windows 11, ROCm from TheRock 10.2, `-DSTRATA_GEOMETRY=q4_lite`, Unsloth UD-… (snippet
  cuts) on a 24 GiB RDNA3 card + the Windows/HIP build recipe. *For us*: the RDNA3 Windows/HIP recipe —
  the 9070 XT's box is Windows HIP too (9289); the recipe is the build-side reference if that box is
  rebuilt.
- **#9344** (scottjoyner, `add Qwen4-35B-A3B benchmax tooling`) — **CHECK (tooling, body empty)**. The PR
  body is empty; title says benchmax tooling for Qwen4. *CHECK*: what the tooling does before reading the
  diff (it is tooling, not a result — no data point).
- **#9195** (qwer12345qwer12345, `derive QSA row geometry from compiled model`) — **NOT-APPLICABLE /
  pattern-note**. `qsa_rows_bench` hard-coded Flash-Next geometry (24 query heads, 2 KV heads, head dim 256,
  indexer 4×128) → the benchmark reports/exercises wrong shapes in builds for another model; fix derives
  geometry from the compiled model. *Pattern note*: our bench/exercise tools hard-coding geometry is the same
  trap (qsa_rows family — the QSA bench shapes in our tree); audit if QSA benches are next touched.
- **#9184** (drakosu, `Exploratory community pilot runs of the draft protocol on Intel Arc A750E 16 GB —
  coder IQ1_M & UD-Q4_K_XL (not a standard result)`) — **NOT-APPLICABLE** (Intel Arc; explicitly not a
  standard result).

**§7 tally — data points that touch our cards**: 9289 (9070 XT gfx1201, 256K FP16-KV Windows HIP), 9202
(gfx1200 sibling, default vs custom track), 9236 (sm_61 Pascal runs IQ3_XXS+MTP — falsifies the sm_70+ IQ
assumption for this stack), 9154 + 9152 (sm_75 2080 Ti 22 GB, class allow-list engine change), 9300 (M1 Pro
Metal baseline), 9219 (MTP two decode modes; no-NVLink PHB), 9259 (agent cache-hit 71.3 %), 9243 (eight-quant
ladder to 1M), 9220 (replica topology), 9269 (our snapshot commit `7db50583b`). The rest are context for
other card classes.

## 4. ALREADY-HAVE — classified this session, with the file:line opened

The 12-09 ALREADY-HAVE table is the baseline and is not repeated. New this window:

| PR | What we already hold | Our file:line (opened this session) |
|----|----------------------|-------------------------------------|
| 9341 | HIP stages pageable weight copies (one H2D per expert through `blocking_staging_`); queued reads bounce | engines/qfn/src/core/expert_cache.cpp:715-723; generate.cpp:15808-15816 |
| 9142 | session-file format v2 with the layer-split stages + stage-count guard | engines/qfn/src/core/conversation_file.cpp:50 (`kVersionSplit = 2`), :882; conversation_file_test.cpp:298-329 |
| 9297 | Metal IQ2/IQ3 down-expert formats parity-tested (IQ3_XXS, IQ2_XXS/XS/S, IQ3_S + the rest) | engines/qfn/metal/tests/expert_parity.cpp:52 |
| 9330/9329 (shape) | elastic vision: lend at request time + idle stop + restart-on-picture | serve/server.py:4526-4578, :4619-4657 |
| 9380 (mechanism) | per-arch exact-default tables with an escape hatch | engines/qfn/src/core/arch_defaults.cpp:20-31, :35-58 |
| 9291 (partial) | head-alias stale-graph guard: ERR + exit instead of crash | generate.cpp:26720-26726 |
| 9165 (switches) | `SAGUARO_Q8_PACKED` (lossless repack), `SAGUARO_CKPT_POOL`, `SLOT_COPY_DIRECT`, `SLOT_COPY_BATCHSYNC`, `SLOT_CKPT_MOVE` — the gfx12 *defaulting* is the port, not the mechanisms | native_mmvq.cu:2014/:2307/:3265; native_mmvq.hpp:103; generate.cpp:353-359, :12195, :16189-16191, :402 |
| 9248 (partial) | the per-row embedding check is already range-aware (a row only loses batching when it carries an embedding) | prefill.cpp:3787, :3809-3824 |
| 9233 (adjacent) | RAM-side knobs: `SAGUARO_KV_HOST_MIB`, `--resident-budget-gib` | layer.cpp:806-813; tier_stats.hpp:10 |
| 9382 (adjacent) | idle unload exists (the wake path 9208's guard would protect) | serve/test_response_jobs.py:83 |
| 9326 (vocab) | static `--draft-vocab` / `mtp/draft_vocab.bin` (theirs is dynamic + fallback) | generate.cpp:29451 |
| 9160 (partial) | a Qwen4-shape QSA compile exists; our TC prompt attention is documented non-bitwise with parity bounds | qsa_prompt_attn_qwen4.cu:1; qsa_prompt_attn.hpp:16 |
| 9187 (partial) | parity guards for the router/plan family (the class 9187's two defects would violate) | route_resident_parity.cpp, resident_plan_parity.cpp, native_multi_parity.cpp, turbo_skip_parity.cpp, metal/tests/route_parity.cpp |
| 9313/9294 (pattern) | our parity tests already take shapes from the compiled geometry | qwen4_quant_exact.cpp, native_expert_parity.cpp |
| 9221 (adjacent) | 4-bit KV exists (`kKvQ4`); the FP16 precision-tail trick is the idea that rides | kv_window_parity.cpp:327 |

## 5. NOT-APPLICABLE — grouped by reason (one line each; detail in the batch named)

- **SYCL / Intel (we do not run Intel):** 9358, 9261, 9223, 9189, the BMG series 9217/9215/9210/9199/9183/
  9182/9180, 9184. (§3 batch 4-5; 9182's causal-block-attention fix is on the Qwen4 DFlash2 port checklist.)
- **Architecture (sm_80+ / sm_89 / sm_120 / NVFP4 / cp.async — no such card among T4 sm_75, P40 sm_61,
  gfx1201, M2):** 9380, 9332, 9331, 9318, 9314, 9293, 9160 (hardware half), 8960. (§3 batch 2.)
- **Shape (their engine's, not ours):** 9379 (fixed router stride — ours is geometry-driven), 9244's "before"
  state is ours but the llguidance fix is a feature decision (§3 batch 3), 9196 (NVFP4 fallback link).
- **Loop (a model feature we do not run — 12-09 §6):** 9095, 9094. Revisit if lp1-loop-adapter lands.
  (§3 batch 4.)
- **q36 (roadmap only, not in our tree):** 9324. (§3 batch 3.)
- **Picture/vision on the Qwen4 path (no picture input):** 9362, 9266, 9248, 9277. (§3 batch 1/3.)
- **FITQ (a new engine/format we do not ship):** 9311, 9326's commits (c)+(d). (§3 batch 3.)
- **SpecMoEOff++ (not in our tree):** 9188. (§3 batch 4.)
- **Their app / GUI / TUI / Docker / Docs / CI / test-infra:** the 33 skip-group items. (§3 batch 5.)
- **Their app's arg passthrough:** 9233, 9321, 9319, 9250. (§3 batch 3/5.)
- **IDEA-only (no port decision owed now):** 9368, 9310, 9309, 9286, 9392, 9393, 9396, 9339, 9208, 9203,
  9213, 9232, 9190, 9175, 9164, 9143, 9334, 9350, 9153, 9268 (paired with 9262), 9255 (paired with 9262),
  9277. (§3 batch 1-4.)

## 6. GPU checks for the manager (this run touched no GPU — the plan's rule)

1. **RX 9070 XT (gfx1201, HIP) — 9169 cap A/B:** Flash-Next DFlash2 with `--draft-cap 4 --draft-conf 0.10`
   vs today's uncapped/no-pruning. Their +14.9..64.8 % is Qwen4 on their engine; ours is Flash-Next on
   gfx1201 — the number is owed, the direction is measured on the card family.
2. **RX 9070 XT — 9165 stack A/B:** default the gfx12 table onto `SAGUARO_Q8_PACKED` + the parallel batch
   stack (the +2.3 % Q8_PACKED number is S26/gfx1151; a gfx12 A/B is owed). Escape: `SAGUARO_GFX12_DEFAULTS=0`.
3. **RX 9070 XT — 9194 CHECK:** run `dflash2_gemm_bench` variant checksums on gfx1201; does our HIP DFlash2
   GEMM select a variant per arch at all, and is the gfx1201 pick measured?
4. **Host CPU (any AVX-512 machine — Zen 4/5, Ice Lake+) — 9292 A/B:** waitCPU on the verify shape
   (`nt >= 2`, T=8/16 rows) of IQ down, `STRATA_IQ512_DOWN`-equivalent on vs off. No card needed beyond the
   usual setup.
5. **T4 / P40: nothing new to run this window** — no sm_75/sm_61 kernel claims landed (the queued Turing
   series is the manager's). 9236 (Pascal cc 6.1 runs IQ3_XXS + MTP at 54-61 tok/s) falsifies the sm_70+ IQ
   assumption for this stack — cross-check the P40's config when the card is next touched; 9154/9152 are data
   only.
6. **Mac M2:** 9300 (M1 Pro 32 GB baseline, same author as 9260/9299) is the reference run; 9260's Metal port
   and 9299's resident-copy audit are code work — no GPU check until a port exists.
7. **16 GB card at 252K — 9156 A/B:** kv-grow VRAM-first vs cache-first (their 1.26x is on a 24 GB card; our
   16 GB cards are the contention shape). CHECK first (does `kvg_ensure` already prefer driver VRAM on any
   path?).
8. **RX 9070 XT box at 256K:** 9289 shows 256K FP16-KV running on gfx1201 Windows HIP (q4-lite 0.1.76) — if
   that box ever runs a 256K agent workload, compare cold/warm against it (the 9262 TTFT pain is measured at
   exactly this context class).

## 7. Data points for our cards

The full tally is §3 batch 6's closing block. The card-relevant set, one line each: **9289** (9070 XT gfx1201,
256K FP16-KV, Windows HIP, cold/warm), **9202** (gfx1200 sibling, default vs custom track), **9236** (Pascal
cc 6.1 runs IQ3_XXS+MTP — the sm_70+ IQ assumption is falsified for this stack), **9154 + 9152** (sm_75 2080
Ti 22 GB stock-vs-engine deltas + the VRAM-class allow-list engine change), **9300** (M1 Pro Metal baseline),
**9219** (MTP has two decode modes; no-NVLink PHB topology — our T4/P40 pair's shape), **9259** (agent cache
hits 71.3 % — the reuse family's workload justification), **9243** (eight-quant ladder to 1M), **9220**
(replica topology, one engine per card behind one port), **9269** (standard-v1 run on our exact snapshot
`7db50583b`), **9371** (RDNA3 Windows/HIP build recipe), **9337** (mixed-arch 4-card layer split, PCIe Gen3
x8 hand-off), **9315** (10 GB card's UD-Q4_K_XL fit), **9228** (64K serving baseline, 168.2 tok/s decode).

## 8. Open questions

1. **The inputs were reconstructed.** The plan's two input files are not in this worktree or its git history
   (the 12-09 intake made the same call): `scratch/Niko1221_Strata.commits.txt` is **empty** (main has not
   moved since 12-09 18:00 PST — its HEAD is 11:26 PST 12-09), and the PR list was rebuilt via the GitHub API
   (146 open PRs created ≥ 2026-12-10T02:00:00Z + the 3 uncited boundary PRs 9095/9094/8960 = **149 — the
   plan's count**). If the manager holds the original inputs, the window definition is worth a diff.
2. **The 94-commit gap on main** (12-08 07:09 → 12-09 11:26 PST) is triaged at title level only (§0.1) —
   outside the plan's PR scope. Two items deserve attention before relevant work: `5173db0965` (the HIP
   kv-grow maps-all-chunks-before-zeroing race — check before any HIP kv-grow work) and `29529a2243` (PLE
   batch-build fencing — check when pk2 merges).
3. **The bulk close** (§0.2): six 12-09 recommendations closed unmerged within 19 seconds (`closed_by` null).
   Was that an upstream triage decision? Ports of 12-09 §2 #5/#6/#7/#9 now target the *idea*, not those
   branches; the live successors are 9395 (arena + page-cache drop), 9318 (gr_parity & T0 verifiers) and the
   still-open #8985.
4. **PR diffs were not fetched.** Classification is from title + body + each PR's own validation tables. A
   port should re-read its branch against main before spending hours (the 12-09 §8.4 rule) — the DRAFTs
   (9363, 9326, 9277, 9153, 9395, 9396, 9318, 9314, 9392) especially: they move.
5. **#9152 is tagged `[Engine]`,** not `[Benchmark]` — the plan's "18 Benchmark" count actually covers 17
   benchmark PRs + this one; classified as engine (§3 batch 6's count note).
6. **Three PRs post-date the plan** (9393, 9395, 9396 — opened 12-11 16:22-16:59 UTC): included and marked
   (§0.3 item 3).
7. **#9256's ticks logic was not fully read this session** — the CHECK in §1 #8 flags a regression test to
   write, not a claim that our #1058 counter is broken.

## 9. What changed, files, tests, commits

- **The only file changed: `REPORT-up-strata-1211.md`** — force-added (`git add -f`) at every commit because
  it matches the shared exclude (`/data/llm/maya/.git/info/exclude:1075`, seen via `git check-ignore`).
  Working data lives in `scratch/` (gitignored): `Niko1221_Strata.prs.txt`/`.tsv` (the 146), `prs_raw.json`
  (bodies for all 230 PRs created ≥ 12-09), `triage.tsv`, `prs_1209_boundary.tsv`, `prs_uncited.tsv`,
  `prev_nums.txt`, `prev_report.md` (the 12-09 report, 713 lines), `gap_commits.txt` (the 94),
  `Niko1221_Strata.commits.txt` (empty).
- **Code: none.** The plan is REPORT ONLY — no code changes, no builds, no GPU runs. `engines/qfn/` untouched
  (so `serve/qfn_engine.py` was not touched either — the extract rule never arose); `serve/` untouched.
- **Tests run: none** — no code changed, and the plan names no test module to run. Every file:line cited in
  this report was opened read-only in this worktree this session; no citation is carried over from the 12-09
  report without being re-opened (the 12-09 §5 NIT-1 lesson).
- **Commits on `saguaro/q1-up-strata-1211`** (each touches only the REPORT, force-added; no Co-Authored-By /
  Claude-Session / Assisted-by lines):
  - `c148120c29` — §0 scope/inputs/method + §0.1 (the 94-commit gap) + §0.2 (the six closed-unmerged) + §0.3
  - `01ebbb5575` — §3 batch 1 (24 items — the look-hard list + the reuse family + the queued ten)
  - `4ffabaa987` — §3 batch 2 (28 items — engine exactness, per-arch defaults, KV formats, the opt-in trio)
  - `62a0dd30fa` — §3 batch 3 (26 items — model features, spec/MTP, Metal, vision, session/serve)
  - `9686ad57f7` — §3 batch 4 (20 items — the SYCL group, multi-GPU selection, the loop-adapter pair)
  - `047173e043` — §3 batch 5 (33 skip-group one-liners)
  - `7880a359da` — §3 batch 6 (17 benchmark reports + 9152, the mis-tagged engine PR)
  - *(this commit)* — §1 (bug-class ranked) + §2 (top 10) + §4-§9
- **Coverage:** 24 + 28 + 26 + 20 + 33 + 18 = **149** — every window PR is itemized or named in a combined
  bullet (9294 in 9313/9294's, 9329 in 9330/9329's, 9094 in 9095/9094's); the only non-window numbers in
  item position are §0.2's six closed-unmerged.