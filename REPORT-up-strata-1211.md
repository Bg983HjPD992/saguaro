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