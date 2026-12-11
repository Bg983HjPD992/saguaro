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