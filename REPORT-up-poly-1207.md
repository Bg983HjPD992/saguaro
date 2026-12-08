# REPORT-up-poly-1207 — upstream intake survey: simplexai-labs/PolyStrata

Task: `PLAN-up-poly-1207.md` (report only, no code changes). Date: 2026-12-07.
Role: coder. Base: `saguaro/q1-up-poly-1207` @ `ec20e9978` (VERSION 1.3.5-dev).

## 0. Method, provenance, and one deviation

The plan names two input files (`plans/q1/upstream-1207/simplexai-labs_PolyStrata.{commits,prs}.txt`)
and a local clone at `/data/llm/ref/polystrata`. **Neither exists inside this worktree**, and the
ref path is outside the worktree (reading it would violate the run's stay-inside constraint), so
the inputs were reconstructed locally and the deviation is recorded here:

- Fresh read-only clone of `https://github.com/simplexai-labs/PolyStrata` into `scratch/polystrata`
  (HEAD `c297bf19c`, 2026-12-06). All upstream hashes/subjects/diffs below come from this clone.
- `scratch/simplexai-labs_PolyStrata.commits.txt` — 76 commits since 2026-12-02
  (`hash|date|author|subject`), via `git log --since=2026-12-02 --pretty=...`.
- `scratch/simplexai-labs_PolyStrata.prs.txt` — 48 open PRs
  (`gh pr list -R simplexai-labs/PolyStrata --state open --limit 300 --json ...`).
- `scratch/commit-bodies.txt` (781 lines, all commit bodies), `scratch/diffstats.txt`,
  `scratch/prs-batch1..4.txt` (bodies for the ~33 most relevant PRs), and the two prior intake
  docs copied for cross-reference (`scratch/PREV-ROADMAP-polystrata.md`,
  `scratch/PREV-ROADMAP-gemma4.md`).

No builds, no GPU runs, no CUDA/HIP tests, no `nvidia-smi`. Nothing outside the worktree was read
or written. `scratch/` is gitignored (`.gitignore:22`); only this report is committed.

**Scale of the upstream window.** PolyStrata's `strata-poly` engine is the same family our QFN
engine descends from: its Qwen4-35B-A3B is GGUF arch `qwen4exp`
(`engines/qfn/include/strata/artifact/model_family.hpp:22`), the arch our QFN engine already runs
(`docs/MODELS.md:366-426`), alongside Qwen3.8-Flash-Next, with CUDA, HIP (gfx1201), and Metal.
So most of this window is **them catching up to things we already have** (PleReader, PLE prefetch,
worker pinning, batch-mtp, cache-bias routing, pipelined expert staging, multi-row AVX2 quant
kernels, kernel row tables), **them fixing defects in shared code**, and **a handful of genuinely
new capabilities** worth porting. The single most valuable upstream artifact for us is a benchmark
on *our* card: `4b1adf73f` — RX 9070 XT (gfx1201), Qwen4-35B-A3B UD-IQ4_XS + BasinKV, 8K→505K
context, 8/8 NIAH PASS, MTP decode 76-87 tok/s at 32K-505K (sweep 54.3-86.9), 578-2409 tok/s prompt, VRAM flat 13.7-14.3 GB
(`scratch/polystrata/docs/bench-results/2026-12-04-community-rx-9070-xt-qwen4-35b-a3b-ud-iq4-xs/README.md`).

## 1. License

PolyStrata is **MIT** (`LICENSE`: "Copyright (c) 2026 Niko1221 and the Strata contributors /
VecSzn and the PolyStrata contributors"). MIT is portable with NOTICE credit. Note: dev's `NOTICE.md`
does **not** yet credit PolyStrata (0 matches) - the credit lives on the **unmerged** X13 branch
(`saguaro/q1-x13-qfn-poly-gains` `NOTICE.md:12-15`, as §4 notes); a port should add it the house way
(NOTICE.md entry + the file header, as X13 did). Per-file notes:

- Several upstream kernels are themselves llama.cpp-derived and stay MIT with attribution
  (e.g. `gdn_mma.cu` HIP body "from llama.cpp PR #29353"; `native_qsa_score.cu`/`native_qsa_indexer.cu`
  "Adapted from llama.cpp"). Our tree already carries llama.cpp-derived QSA code under MIT headers
  (`engines/qfn/src/kernels/cuda/native_qsa_score.cu`, `native_qsa_indexer.cu`), so attribution
  practice matches.
- BasinKV is clean-room from Zellige AI `basinkv` (Apache-2.0) and the OasisKV paper; their
  implementation is MIT. Porting their code is MIT + NOTICE.
- The Looped Qwen4 sidecar adapter (`dbfda7b9d`) is MIT per its RFC; the *reference* repo
  `jasontitus/loopedqwen-next` license is unconfirmed — if the sidecar is ever ported, verify that
  repo's license first (open question Q3).
- The curated draft vocab (`9fb8d0ce0`, `terminal/data/draft_vocab.bin`, 106,299 tokens) and the
  ZHA index data (`336`, `terminal/data/zha/*.bin`) are in-repo data files, MIT as part of the repo.
- Nothing in this window is unlicensed/ideas-only. No file had to be downgraded to "idea only" for
  license reasons.

## 2. Top 10 PORT candidates, ranked by expected value

Expected value = (our fleet exposure) × (their measured gain) × (confidence) ÷ (effort × risk).
"exact" = bit-identical / answer-preserving; "numerics-changing" = output may differ, so opt-in +
KL/NIAH gate per house precedent (route-prior, GDN MMA). Effort is rough agent-hours.

### 1. Qwen4 decode + DFlash2 kernel-fusion set — `316008cc7` + `eb5ff835a`
What it gives: their optimized Qwen4 decode and DFlash2 throughput path — fused GDN/GR/QSA decode
kernels, `full_snaps_`, swiglu+Q8_1 fusion, GR fence removal, `native_mmvq` B6=2, whole-PDL,
~150 fewer launches/step. **Exact** (their claim: 12/12 bit-exact greedy parity on a 4090 D;
several fusions are bit-preserving by construction). Engine: QFN, CUDA **and** HIP.
Evidence: **+19-33% decode** on RTX 4090 D, 12/12 bit-parity.
Why it ranks first: it lands on our flagship model (Qwen4-35B-A3B) across our whole NVIDIA fleet
(T4, P40) and the RX 9070 XT; decode is the bottleneck everywhere, and launch-overhead reduction
matters most on PCIe-bound T4 staging and on MTP/DFlash2 verify windows. We already have pieces
(`fused_gr_qwen4.cu`, `gdn_conv_fuse.cu`, `native_mmvq.cu`, PDL in `native_bf16.cu`/`native_mmvq.cu`)
so this is a **diff-and-take** of the fusion set, not a rewrite.
Risk/effort: **M-L, 16-40 h** across the fusions; low-med (each fusion needs a parity test on
T4/P40/9070 XT; large regression surface). Audit note: their `eb5ff835a` also fixes DFlash2 tag
race, `validate_taps`, `kRing` bounds — fold into item 7. Their `WeightQuant kAuto→Q8_0` data
(drafter AL 3.24-3.56 for Q8_0 vs 1.82-2.59 for Q4_0) is a flag on our `df2_head_q4` choice.

### 2. Tiled QSA indexer scoring + coalesced top-k for long prompts — PR `563`
What it gives: a tiled QSA indexer-scoring kernel and coalesced top-k that cut long-prompt QSA cost.
**Exact** (bit-identical; their bit-test covers 478,841 scores). Engine: QFN, CUDA + HIP.
Evidence: **+19.5% / +20.7% on 157K-token prompts**.
Why: long-prompt prefill is exactly our T4 / 9070 XT / 16 GB-card scenario, and our agent workloads
are long-context. We already have the QSA indexer/scoring path
(`native_qsa_indexer.cu`, `native_qsa_score.cu`, `qsa_select.cu:801-1255 block_scores_simt /
block_scores_multi_body`); this is a kernel-local tiling change, bit-testable on card.
Risk/effort: **M, 8-16 h**; low (kernel-local, exact, has a reference bit-test).

### 3. BasinKV sparse KV offload — `a4bc58274` + `654eab842` + `4d7c4b34c` (+ PRs `557`, `569`, `500`)
What it gives: opt-in sparse KV offload (hot slab + block selection) that holds 128K-505K context
on 16 GB cards with flat VRAM. **Numerics-changing** (sparse block selection changes attention) →
opt-in + KL/NIAH gate. Engine: QFN, CUDA + HIP (Metal door via PR `500` if wanted).
Evidence: **RX 9070 XT (our card)** 505K context, 8/8 NIAH PASS, MTP decode 76-87 tok/s at 32K-505K (sweep 54.3-86.9), VRAM flat
13.7-14.3 GB (`4b1adf73f`); M4 64K batch-4 3.28× vs q8_0; RX 6700 XT 262K (`9cc168693`).
Why: this is the one genuinely new long-context capability in the window, and the only one with a
measurement on our exact GPU. PR `557` (`--basinkv-qsa`) selects blocks with the model's own trained
QSA indexer — the better scorer for Qwen4 than Quest/Sphere; if we port BasinKV, use that approach.
Risk/effort: **L, 40-80 h**; medium (new subsystem: pool, index, host tier, rollback, conversations;
HIP UVA gotcha `60e90045b` — we already use `cudaHostGetDevicePointer` in
`engines/qfn/tests/hip/prefill_native_batch.cpp` and `core/host_graph_launch_test.cu`, so the fix is
known; answer-changing policy gate needed).

### 4. HIP chunked GDN MMA prefill for RDNA3/RDNA4 — PR `519`
What it gives: `STRATA_GDN_MMA=1` chunked GDN MMA prefill for gfx11/gfx12. **Numerics-changing**
(prefill MMA vs chunked SIMT) → opt-in + KL gate. Engine: QFN, HIP, gfx1201.
Evidence: their policy test; the KL 0.00014 / top-token 1/20 figures are PolyStrata's own, recorded in
the n4 roadmap (`ROADMAP-polystrata.md:227-230` on `saguaro/q1-n4-polystrata-models`) from upstream's
data - X13 compared gdn_mma without measuring it (`e90cb2478`: "compared, not duplicated"). GDN is 30 of
40 Qwen4 layers; on RDNA4 the GDN prompt path currently falls back.
Why: our only AMD card is gfx1201, and AMD = CUDA is first-class; we already ported GDN chunk to
sm_75 FP16 TC (`engines/qfn/src/prefill/gdn_chunk_sm75.cuh`, x6's work), so the pattern exists.
Risk/effort: **M, 16-24 h**; medium (WMMA body port to our HIP build; `hip_unsloth_wmma.hpp`
dependency to check; answer-changing gate).

### 5. HIP GDN prompt scan, two columns a wave — PR `558`
What it gives: the GDN prompt scan doing 2 columns/wave, 8/block. **Exact** (bitwise the same).
Engine: QFN, HIP.
Evidence: scan **770.7 → 389.9 ms** (2×), +1.8% prompt on an RX 5700 XT, same MD5.
Why: AMD = CUDA first-class; if our HIP prompt GDN path has the same per-token scan shape this is a
cheap win. We have `gdn.cu` / `native_gdn.cu` / `fused_gdn.cu` to diff against their
`gdn_state_reg_kernel`.
Risk/effort: **S-M, 4-12 h** (after diff; if our scan shape differs it becomes a rewrite); low.

### 6. Draft-head acceleration: curated vocab + quantized MTP/DFlash2 head — `9fb8d0ce0` + `ef3f90eab`
What it gives: opt-in 106K curated draft vocab (`--draft-vocab-file`), 4-bit Q4_0 draft LM head
(`--draft-head-q4`), and a 2-bit MTP head (`STRATA_QWEN4_DRAFT_HEAD2=1`). **Guesses change** →
verify windows differ → near-tie answer flips possible (they document this; opt-in). Engine: QFN,
CUDA + HIP.
Evidence: **+22% RU, +7% JA decode tok/s** (84.78 vs 69.29 / 81.83 vs 76.25, `ef3f90eab` - decode
throughput, not MTP acceptance); DFlash2 round **−17-19% GPU time** (`9fb8d0ce0`); Q4_0 draft rows pack
to **116.8 MiB** for 106K rows (vs 170.3 MiB Q6_K / 220.6 MiB Q8_0 → **53.5 / 103.8 MiB saved**); the
2-bit head's copy **costs** 152 MiB VRAM (`ef3f90eab`: "which English text gets nothing for").
Why: multilingual decode throughput and VRAM headroom on 16 GB cards; the vocab file is in-repo and
MIT. Audit our MTP head path first (do we restrict to 131,072 rows? is it quantized? we have
`df2_head_q4` and `dmtp dvocab`).
Risk/effort: **M, 8-16 h** after the MTP-head audit; low-med.

### 7. Defect-class audit + targeted fixes — `ebd4158ae`, `811d80deb`, `8161c2835`, `740d1459f`, `d72af6801`
What it gives: a checklist of Qwen4 bug classes their sanitizer caught in shared code that **could
exist in ours**, because we run the same GGUFs:
  - `ebd4158ae` 16B expert-slot alignment — 16 of 41 UD-IQ2_XS layers had `slot_bytes%16==8`,
    silently disabling the 16B `cp.async` path. Our packs are the same GGUFs → **audit + fix**.
  - `811d80deb` `--kv-resident` QSA `idx_pool` OOB crash at ≥32K context — we run 256K-1M → audit.
  - `8161c2835` MTP `draft_input_q4` MMQ crash when prompt buffers are lent → audit.
  - `740d1459f` `block_sum` WAR race + DFlash2 window clamp → racecheck our df2 head reduction.
  - `d72af6801` Qwen4 80K+ multi-turn corruption/SIGSEGV (stream sync / ahead invalidation / NaN
    router guard) + 32 GB PLE-warmer budget → audit.
**Exact** (bug fixes). Engine: QFN.
Why: correctness/robustness on our flagship paths, cheap, and the slot-alignment item is concrete
and measurable on our quants.
Risk/effort: **S-M, 8-16 h**; low.

### 8. batch-mtp sizing audit + shared-prefix KV — PRs `570`, `545`
What it gives: (a) audit our `--batch-mtp` / `SAGUARO_BATCH_MTP` / `SAGUARO_PIPED_MTP`
(`engines/qfn/src/program/generate.cpp:837,3372` batch-mtp; `:6271,6275` `SAGUARO_PIPED_MTP`) against
their buffer-sizing bug classes (`at_rows`/`step_h_`/`moe_card` scratch when `card_rows > buf_rows`);
(b) their automatic
shared-prefix KV LRU + atomic `warm_start` under batch, and the `_system_turn_end`
**multi-system-turn** fix (Qwen4 tool markup). We already have `--batch-mtp`, piped MTP, and
pinned-prefix conversations + frontend prefix reuse. **Exact** (buffer sizing + prefix boundary;
auto-prefix is KV reuse, exact if the boundary is right). Engine: QFN + `serve/`.
Why: agent multi-slot throughput; their `_system_turn_end` multi-system-turn fix is a real Qwen4
correctness item for tool-markup prompts.
Risk/effort: **S-M, 4-12 h**; low.

### 9. `--stage-next` without the ring: gather-ahead for unpinned sources — PR `538` (+ `837329d59`)
What it gives: the next layer's experts copied behind a layer's last call, gathered ahead where
there is no pinned copy. **Exact** (same MD5). Engine: QFN, HIP prompt staging.
Evidence: **+12% prompt on an RX 5700 XT** (the no-pinned-copy case).
Why: our stager already pipelines ("the next layer's experts arrive during its attention half",
`engines/qfn/src/prefill/prefill.cpp:225-290`, `SAGUARO_PREFILL_CPU_SHARE`), but the *gather*
variant for unpinned/HIP sources is new. Relevant to the RX 9070 XT prompt path. Diff our
`FileExpertSource` upload path first — if HIP pins, the no-pinned case may not apply.
Risk/effort: **M, 8-16 h**; low-med (ring interaction; our stager differs from theirs).

### 10. Looped Qwen4 sidecar — evaluate — `dbfda7b9d`
What it gives: opt-in Looped Qwen4 sidecar (loop passes + cross-pass bridge, ~678-line reference)
for our flagship. **Numerics-changing** (a different model). Engine: QFN (if adopted).
Evidence: author scorecard LiveCodeBench **48.33 → 66.67%**, AIME **86.67 → 93.33%**; MIT adapter
(`sliderforthewin/Looped-Qwen4-35B-A3B`).
Why: potentially large coding-reasoning gain on our flagship, but research-stage. **Evaluate first
(S, 2-4 h: read `docs/research/looped_qwen4_rfc.md`, reproduce the scorecard); port only if it
holds (L, 40-80 h).** Verify the reference repo's license before any port (Q3).
Risk/effort: eval **S**; port **L**; medium (research-stage model).

### Cheap docs-evidence intake (not a code port — fold into SPEEDS.md / MODELS.md / fit tables)
`4b1adf73f` (9070 XT + BasinKV, our card), `a70c1009a` (Flash-Next ISTA on gfx1100: MTP +46-53%
decode with RAM experts, 32K prefill regression −14%), `d8ba367bb` (A5000 16 GB: DFlash2 vs MTP vs
none), `9cc168693` / `d12660328` / `7ad625e40` / `c297bf19c` / PRs `571` / `551` / `521` (RX 6700 XT,
RX 7900 XTX, RX 5700 XT, community Qwen4 reports). Effort **S, 2-4 h**, no risk. This is the only
RX 9070 XT + Qwen4 data that exists and the only Flash-Next MTP-on-RDNA3 numbers; worth 2-4 h.

## 3. Full classified table

Legend: **AH** = ALREADY-HAVE (our file:line) · **NA** = NOT-APPLICABLE (reason) · **P** = PORT (see
§2 number) · **I** = IDEA (borrow the approach even if not portable as-is).

### 3.1 Commits (76, since 2026-12-02)

| Hash | Subject (short) | Class | Note / our anchor |
| --- | --- | --- | --- |
| `1a196d94f` | Qwen4 tokenizer/serve/setup/docs | AH | we run Qwen4-35B-A3B: `docs/MODELS.md:366-426`, `serve/qwen4_encoding.py`; they are catching up |
| `d9eeb3511` | native DFlash2 drafter (CUDA/HIP + Metal stub) | AH+I | our DFlash2: `engines/qfn/src/core/dflash2.cpp`, `kernels/cuda/dflash2.cu`, `df2_head_q4`; I: safetensors auto-detect, in-place LM-head slice, zero-extra-VRAM host embed callback |
| `37b1d2adf` | TUI strip DFlash2 flag | NA | their TUI |
| `eb5ff835a` | wire DFlash2 + fused GDN/GR/QSA decode | **P1** | fusion set; also DFlash2 tag-race/`validate_taps`/`kRing` fixes → P7 |
| `82a2f80a5` | merge | NA | merge commit |
| `740d1459f` | block_sum WAR race + DFlash2 window clamp | **P7** | racecheck our df2 head reduction |
| `6e52a660c` | register STRATA_POLY_DF2_* settings | NA | their settings system |
| `9ac8d3116` | Qwen4 Metal port | I | Metal compare cluster (§3.3); their parity-test pattern is good |
| `dae83b2ce` | merge | NA | merge commit |
| `8161c2835` | MTP draft_input_q4 MMQ crash (lent buffers) | **P7** | audit |
| `bb3681d67` | mkostemp fallback (no O_TMPFILE) | NA | we don't use O_TMPFILE; note silent-failure audit pattern |
| `8a22bd21b` | Metal Qwen4 opt + native DFlash2 Metal | I | Metal compare (M5 Ultra 62→108 tok/s no-draft) |
| `a83a70040` | docs 4-platform bench + HIP portability | I | evidence |
| `1baa58433` | cap default_threads to a NUMA node | I | audit: our thread count vs NUMA node; we have `numa_cpus` pinning (`include/strata/platform/numa_cpus.hpp`, `core/numa_place.cpp`) but no `stay_near` equivalent |
| `a31f4a917` | merge | NA | merge commit |
| `1e94bebfc` | merge | NA | merge commit |
| `7989befa2` | merge | NA | merge commit |
| `9e2cda9f3` | docs bench summaries | I | evidence |
| `811d80deb` | kv-resident QSA idx_pool OOB ≥32K | **P7** | we run 256K-1M → audit |
| `ebfdf3c43` | docs Qwen4 8K-256K + 5060 tuning | I | evidence |
| `316008cc7` | Qwen4 decode + DFlash2 opt (+19-33%) | **P1** | 12/12 bit-exact, 4090 D |
| `ce3c52b9b` | merge | NA | merge commit |
| `654eab842` | BasinKV Qwen4 (qwen4exp) | **P3** | |
| `feeb6f017` | merge | NA | merge commit |
| `a4bc58274` | BasinKV Qwen35 | **P3** | qwen35moe path removed in 1.3.0 (`docs/SETTINGS.md:2564`); Qwen4 variant is the relevant one |
| `60e90045b` | BasinKV HIP cudaHostGetDevicePointer fix | P3-note | UVA gotcha; we use `cudaHostGetDevicePointer` in `tests/hip/prefill_native_batch.cpp`, `core/host_graph_launch_test.cu` |
| `df2c3ff30` | sh_gate_inp FP32 on Metal | I | Metal compare |
| `44e27e9d3` | HF_REVISIONS pins + Groot basinkv + docs | I/audit | re-pin our Qwen4 pin to their `85a51187d937d87d799be9a10fa30732ee31432c`; rest NA (their TUI/docs/test casing) |
| `12b879958` | ABI build regressions + sentinel n_expert OOB | NA/audit | their build; note sentinel-OOB class |
| `d72af6801` | Qwen4 80K+ multi-turn corruption + 32GB PLE warmer | **P7**+I | audit stream-sync/ahead/NaN-router; I: PLE page warmer (we have none; `ngram.cpp:37 g_ple_prefetch` is read-ahead only) |
| `dbfda7b9d` | Looped Qwen4 sidecar | **P10** | evaluate; MIT adapter, ref-repo license unconfirmed |
| `e59a61ea4` | TUI Windows CI flakes | NA | their TUI/CI |
| `486788442` | defer cold pool when all experts fit | I/audit | our pool/io_pf gating when outside==0; relevant to P40 24GB + IQ2_XS fully resident |
| `dd319e05b` | hipBLASLt gfx1101 table | NA | card we don't own; we have `engines/qfn/src/prefill/hipblaslt_tuning.hpp` mechanism |
| `4578ed9a6` | --custom-gguf MTP sidecar | I | setup convenience; we warn + run without drafting |
| `3137bc98b` | reasoning_effort xhigh (Qwen3.8) | NA | Flash-Next runs Qwen's own template - levels xhigh/high/low/off (`tools/qwen4/chat_template.jinja:99-100`, `docs/MODELS.md:452-453`), xhigh its default (`tools/maya_quants.py:48-50`; upstream's 3137bc98b body: "xhigh is that template's own default level"); Qwen4 encoding already has xhigh (`serve/qwen4_encoding.py:127`). The no_think/low/high/max at `serve/frontend.py:84-85` is Hy4-flash's template, not Flash-Next's |
| `c721c9836` | IQ4_XS four-row AVX2 | AH | `engines/qfn/src/kernels/cpu/iq_avx2_rows.inl:82` multi-token `row_dot` (included at `iq_avx2.cpp:374,380`); compare their 4-row decode pattern |
| `0d32efd40` | IQ4_XS/Q4_K multi-activation-row AVX2 | AH | same |
| `26971b106` | NVFP4 four-row AVX2 | AH | we ship NVFP4 weights (Inkling-2 experts layers 0-39, `docs/INKLING2.md:27`) and NVFP4 CPU kernels (`src/ik2/ik2_cpu.hpp:41-42 nvfp4_rows`, `src/ik2/ik2_lane.cpp:585-586` `nvfp4_512`/`nvfp4_256`); compare their 4-row/AVX-VNNI shape against our `nvfp4_256`/`nvfp4_512` |
| `de0fe5b9f` | Metal QSA simdgroup_matrix (10× 4K prefill) | I | Metal compare; our Metal `qsa*.metal` exists |
| `4d7c4b34c` | BasinKV Inkling 2 | **P3** | we run ik2 |
| `f674f9fd4` | prompt row tables by a kernel | AH | `engines/qfn/src/prefill/prefill.cpp:1031` grouping tables in mapped pinned memory, kernels read them |
| `837329d59` | --stage-next (ring) | AH+**P9** | `prefill.cpp:225-290` pipelined; gather variant = P9 |
| `1770e6a65` | --pin-workers (Linux) | AH | `engines/qfn/src/kernels/cpu/pool_affinity_linux.hpp`, `core/expert_source.cpp:660 sched_setaffinity` |
| `a5063ce43` | QSA prompt 8-head from registers (same bits) | P2-compare | our `qsa_prompt_attn.cu` is shape-specialized (`qsa_prompt_attn_qwen4.cu` = 3-line `SAGUARO_KGEO_QWEN4` spec) |
| `3e717f596` | 8-head QSA parity test | I | test pattern |
| `757cbdabe` | Metal short4/TG-LUT decode GEMV | I | Metal compare |
| `7ad625e40` | poly.11 rdna2 bench RX 6700 XT, Qwen4/Qwen3.6 64K vs poly.10 | I | evidence; cited in §2's cheap-intake row, row added so every window commit is classified |
| `d12660328` | bench 10 models RX 6700 XT | I | evidence |
| `9cc168693` | bench BasinKV RX 6700 XT 128K/262K | I | evidence for P3 |
| `5c04b6554` | TUI CI hipBLASLt expectation + Windows timing/isolation flakes | NA | their TUI/CI |
| `7cef9524a` | poly.11 red-team P1s | audit | racecheck pattern; their specific bugs NA |
| `7f66d6e33` | docs settings-register | NA | their docs |
| `b7255beab` | poly.11 quick fixes (UMA, custom-gguf, bell, logit_bias, ABI) | NA/audit | we have logit_bias; note UMA guard + bell-sync classes |
| `e2a2ab0ff` | docs bench index | I | evidence |
| `a70c1009a` | bench RX 7900 XTX Flash-Next ISTA/Coder/Uncensored MTP | I | evidence; MTP +46-53% decode (RAM experts), 32K prefill −14% |
| `4b1adf73f` | bench RX 9070 XT (gfx1201) Qwen4+BasinKV | I | **our card**; 505K, 8/8 NIAH, MTP decode 76-87 at 32K-505K (sweep 54.3-86.9), flat 13.7-14.3 GB |
| `d8ba367bb` | bench A5000 16GB DFlash2 vs MTP vs none | I | evidence; drafter selection |
| `ef3f90eab` | 2-bit MTP draft head (STRATA_QWEN4_DRAFT_HEAD2) | **P6** | |
| `0794bc505` | --ple-direct (direct PLE reader + reserve exclusion) | AH+I | we have the pieces but are not the origin: `engines/qfn/src/ngram/ple_reader.cpp`, `ngram.cpp:345 PleIo::Direct`, `:37 g_ple_prefetch=true` all entered with the Strata import `4f780fe71` (2026-11-18, present at import; QFN descends from Strata, `NOTICE.md:3-4,7`), and their Direct reader predates ours (their `01529aaa8` 2026-09-24; `0794bc505` body: "the Direct reader the Flash Next engine uses", "PR #440's"); I: `direct_file_bytes` reserve exclusion |
| `f7768f0a1` | decode regression fix (VRAM deadband, Win32, worker spin) | audit/NA | deadband/rate-limit pattern; Win32 parts NA |
| `f076926ea` | shared vision projectors above local GGUF dir | I | setup dedup; minor |
| `25c777690` | Qwen4 native unrotated NVFP4-G16 KV (--kv nvfp4) | NA | SM80+ CUDA only; fleet is sm_75/sm_61/gfx1201/Metal; they refuse non-CUDA and pre-SM80. Revisit if fleet gains Ampere+ |
| `ebd4158ae` | align MoE expert slots to 16B + drain swaps on resize | **P7** | 16/41 UD-IQ2_XS layers misaligned on their side; same GGUFs as ours → audit + fix |
| `868ca4edf` | Inkling2 BasinKV prefill + stream/VMM hazards | audit/NA | settle-before-read, mirror-sync, lent-clear-per-map classes for our VMM/stager paths |
| `c3af557be` | metal_compat host __float2half exponent bug | NA | no `cuda_fp16.h` shim in `engines/qfn/metal/include/metal_compat/`; note test pattern |
| `461eeedf3` | poly.12 RC red-team P0/P1 | audit | racecheck list for manager |
| `b0dfd3792` | catch inline malformed <tool_call> (ToolMarkupHold) | AH+I | `serve/frontend.py:984` tag scanning inside parameter values, `:1521-1526` partial-value `raw_decode` in `_stream`; compare `dead_markup_tail` case |
| `9fb8d0ce0` | 106K curated draft vocab + Q4_0 draft LM head | **P6** | |
| `cf69a8b0b` | pageable fallback for h_res_ + lock_loop guards | NA | Windows WDDM; note exception-safety pattern |
| `10196c5c9` | std::map in dflash2 JsonVal (GCC 11.4) | NA | no `JsonVal` in our dflash2 |
| `e00a045a0` | host FP16 conversion unit test (metal_compat) | NA | same as `c3af557be` |
| `a0bf60045` | TUI fail-fast Windows hip image gen | NA | their TUI |
| `8dbf935fc` | Metal lossless 256-K MMA256 + moe_sum_v4 | I | Metal compare |
| `3e4a34f4f` | GPU cache-bias routing (gate=4) Qwen4/Qwen3.5 | AH+I | `engines/qfn/src/kernels/cuda/route_prior.cu` (`SAGUARO_ROUTE_PRIOR`, arXiv 2412.00099); X13 ruled their snapshot's route-prior not portable; I: gate=4 weight-renorm variant (answer-changing → keep off / KL gate) |
| `c297bf19c` | bench community Qwen4 reports (#491/#522/#524) | I | evidence |

### 3.2 Open PRs (48)

| PR | Branch / subject (short) | Class | Note |
| --- | --- | --- | --- |
| 571 | qwen4-iq2-s-gfx1102 bench | I | evidence (512K, MTP depth) |
| 570 | feat/qwen4-batch-mtp | **P8**+AH | we have `--batch-mtp`/`SAGUARO_PIPED_MTP` (`generate.cpp:837,3372`; PIPED at `:6271,6275`); audit their `at_rows`/`step_h_`/`moe_card` sizing bug classes |
| 569 | feat/basinkv-batch | **P3** | multi-seq sparse KV, Metal + CUDA/HIP |
| 564 | feat/qwen4-lora-setup | NA | we offer no LoRA; depends on 523 |
| 563 | feat/qwen4-qsa-prompt-tiled | **P2** | tiled QSA indexer + coalesced top-k, same bits |
| 562 | feat/profiler-trace (TTRACE) | I | observability; we have `/metrics` (`serve/engine_stats.py`); theirs adds phase events + `/v1/trace` + NVML throttle reasons |
| 558 | feat/hip-gdn-scan-pairs | **P5** | scan 2 cols/wave, bitwise same, 2× |
| 557 | qsa-basinkv-select | **P3** | `--basinkv-qsa`: select blocks with the model's own QSA indexer (best scorer for Qwen4) |
| 556 | feat/sycl-poly-windows (Battlemage) | NA/I | no Intel Arc; `docs/INTEL_ARC.md` refuses; reference for a future intel backend |
| 553 | gfx1010 mmvq B6/TSUM | NA | RDNA1 hardware we don't run; bitwise same |
| 552 | gfx1010 Q6_K RDNA1 | NA | RDNA1 |
| 551 | bench RX 7900 XTX inkling2/qwen4 | I | evidence |
| 550 | poly-vram-pool-hip-margin (Windows) | NA | Windows HIP |
| 549 | poly-vram-pool-windows-hip-v2 | NA | Windows HIP |
| 548 | gfx1010 prompt SAD int8 | NA | RDNA1 |
| 547 | gfx1010 stream-stage | NA/I | RDNA1; **evidence** staged-tiles/stream-stage defaults pay off (supports X13 default-on after card tests) |
| 546 | gfx1010 expert-tiles | NA/I | RDNA1; same evidence note |
| 545 | feat/batch-shared-prefix | **P8**+I | audit `_system_turn_end` multi-system-turn (Qwen4); I: automatic shared-prefix LRU; we have pinned-prefix + frontend reuse |
| 544 | gfx1010 prompt PKMAD int8 | NA | RDNA1 |
| 543 | gfx1010 prompt int8 (2.2×) | NA | RDNA1 |
| 541 | metal-flash256-mma-stage-shrink | I | Metal compare |
| 538 | feat/poly-stage-next-gather | **P9** | gather-ahead for unpinned sources, +12% prompt RX 5700 XT |
| 536 | qwen4-metal-fused-gdn-seqs | I | Metal compare |
| 535 | poly-shard-flag (--shard) | NA/I | check our `gguf_reader` for renamed-split handling; minor |
| 529 | ci self-hosted release workflow | NA | their CI |
| 523 | feat/gguf-lora-hot-swap | NA/I | feature we don't offer; revisit if demand |
| 521 | bench RX 5700 XT poly.11 | I | evidence |
| 520 | feat/poly-learned-guesses [WIP] | I | we have score-based `warm_scored` (`expert_source.cpp:1079-1148`); theirs learns correction 2-layers-ahead; WIP, no gain on their machine; monitor |
| 519 | feat/hip-gdn-mma-rdna3-rdna4 | **P4** | `STRATA_GDN_MMA=1`, gfx11/gfx12 |
| 518 | wddm-vram-guard-stale-dxgi | NA | Windows WDDM |
| 512 | qwen4-metal-draft-bell | I | Metal compare |
| 501 | feat/qwen4-dense-requant | I | quality trade; never-upsize guard pattern; we have our own quant ladder |
| 500 | feat/metal-basinkv | **P3** | Metal door; M2 32GB marginal |
| 499 | metal-16gb-balanced-budget | NA/I | our Mac is 32GB M2 Max; compare |
| 475 | qwen4-metal-decode-fusion | I | Metal compare |
| 474 | metal-shared-event-doorbell | I | Metal compare |
| 473 | qwen4-metal-ple-direct | AH/I | not our origin: the direct PLE reader entered with the Strata import (`4f780fe71`, 2026-11-18) and upstream's predates it (`01529aaa8` 2026-09-24 / PR #440); Metal compare |
| 465 | feat/qwen4-ple-read-ahead | AH | `ngram.cpp:37 g_ple_prefetch=true` (on by default) |
| 460 | feat/metal-gpu-dynamic-pruning | I | answer-changing; Metal-only |
| 459 | metal-apple9-sme2-prefill | NA | M2 Max has no SME2 (that's M4+); hardware |
| 458 | metal-inkling-decode-fusion | I | Metal compare; we run ik2 on Mac |
| 457 | metal-16gb-headroom-setup | NA/I | our Mac is 32GB; compare |
| 455 | sycl-poly-inkling2-decode | NA/I | no Intel Arc |
| 454 | sycl-poly-inkling2 (DFlash2, Arc B390) | NA/I | no Intel Arc |
| 411 | inkling2-decode-warps (short rows) | I | same bits, +9-13% RTX 3070 Ti Laptop; needs kernel-shape analysis; T4 relevance uncertain |
| 408 | sycl-poly-attn-dec (Qwen3.6) | NA/I | no Intel Arc; qwen35moe path removed |
| 399 | sycl-poly-qwen36 | NA/I | no Intel Arc; qwen35moe path removed |
| 336 | inkling-zha-index | I | ZHA over full-attention layers, opt-in; answer-changing (KL 0.0166); HIP-refused → no AMD value; we have ik2 latent cache + host KV |

### 3.3 Metal compare cluster (IDEA only — different codebase, generation gap)
Our Metal engine (`engines/qfn/metal`, M2 Max) is a generation behind their M4/M5-Ultra targets, so
these are **compare/idea** items, not ports: `9ac8d3116`, `8a22bd21b`, `df2c3ff30`, `de0fe5b9f`,
`757cbdabe`, `8dbf935fc`, PRs `541`, `536`, `512`, `475`, `474`, `458`, `457`, `499`, `500`. Their
Qwen4 Metal parity-test pattern (`poly_qwen4_parity`) and the M5-Ultra numbers (62→108 tok/s
no-draft) are the useful references. No Metal port is in the top 10.

## 4. Prior-intake cross-reference (not repeated here)

- **`ROADMAP-polystrata.md`** (branch `saguaro/q1-n4-polystrata-models`, `507555673`) already
  classified: the qwen35moe model family (Qwen3.6/Clover/Groot/Laguna/Kolibri/Flint), inkling2/dsv41/
  glm5next improvements, and the shared-path items GDN MMA (sm_75), `--kv q8_0`, staged-tiles,
  route-prior, stream-stage. **Note:** our q36 driver (`engines/qfn/src/qwen35`) was removed in 1.3.0
  (`docs/SETTINGS.md:2564`), so qwen35moe-specific upstream work (BasinKV Qwen35 `a4bc58274`, SYCL
  Qwen3.6 PRs `399`/`408`) is N/A unless a qwen35moe GGUF is re-cataloged.
- **`ROADMAP-gemma4.md` §2A** (`6c4d24942`) already audited the PolyStrata gemma4 class.
- **X13** (branch `saguaro/q1-x13-qfn-poly-gains`, `7eed2f5d3`/`f95fa719c`/`4f4e4ecc8`, review
  `f7460a274`, report `e90cb2478`) already classified + ported **staged-tiles MMQ** and
  **STREAM_STAGE**, and ruled out **gdn_mma**, **`--kv q8_0`**, **STRATA_ROUTE_PRIOR** for that
  snapshot. X13 is **unmerged**, and its q36 target (`engines/qfn/src/qwen35`) was removed in 1.3.0 —
  flag for the manager. Where this report touches those items I point at X13's decision rather than
  re-deriving it: `--kv q8_0` is **AH for us** regardless (`engines/qfn/src/kernels/cuda/kv_q8.cu`);
  route-prior is **AH** (`route_prior.cu`); staged-tiles/stream-stage are **X13's** (PRs `546`/`547`
  are RDNA1 evidence that those defaults pay off).

## 5. Tests run / GPU tests

**None.** This is a report-only intake task: the plan names no test module, and the run constraints
forbid builds, GPU use, CUDA/HIP test binaries, the engine, and `nvidia-smi`. No GPU test is owed
*by this report*.

When any top-10 item is implemented, the manager-side card verification it would owe (listed now so
nothing is forgotten):

- **P1 (fusions):** bit-parity vs current engine on T4 (sm_75), P40 (sm_61), RX 9070 XT (gfx1201);
  greedy-decode parity per fusion; MTP/DFlash2 verify-window parity.
- **P2 (tiled QSA):** on-card bit-test of indexer scores (their reference: 478,841 scores) + long-prompt
  prefill timing on T4 and 9070 XT.
- **P3 (BasinKV):** KL gate vs dense KV + NIAH pass at 128K/256K/505K on 9070 XT; HIP UVA
  (`cudaHostGetDevicePointer`) check; VRAM-flat confirmation.
- **P4 (GDN MMA HIP):** KL gate (their 0.00014, recorded in the n4 roadmap) + top-token diff on gfx1201; prompt timing.
- **P5 (GDN scan pairs):** bitwise-same MD5 vs current scan on gfx1201 + scan timing.
- **P6 (draft head):** MTP acceptance on EN/RU/JA + verify-window diff disclosure on 9070 XT/T4.
- **P7 (defect audit):** racecheck (compute-sanitizer) on the df2 head reduction + the 16B slot path on
  our UD packs; `idx_pool` bounds at 256K/1M on 9070 XT.
- **P8 (batch-mtp / shared-prefix):** batch parity + `_system_turn_end` multi-system-turn tool-markup
  case on 9070 XT.
- **P9 (stage-next gather):** prompt timing on gfx1201 (and T4 if the unpinned path applies) + same-MD5.
- **P10 (Looped Qwen4):** reproduce the author scorecard (LCB/AIME) before any port; then full eval.

## 6. Open questions

1. **X13 merge status.** X13's q36 target was removed in 1.3.0; should the staged-tiles/stream-stage
   ports be re-based onto the Qwen4 path, or are they moot? (Affects how PRs `546`/`547` evidence is used.)
2. **BasinKV appetite.** P3 is the highest-value *new* capability but also the largest (40-80 h,
   new subsystem, answer-changing). Is the 16 GB-fleet long-context story (505K on a 9070 XT) worth
   the subsystem, or do we prefer extending kv-stream/INT4 KV? Needs a manager call before committing.
3. **Looped Qwen4 reference license.** `dbfda7b9d`'s adapter is MIT, but the reference repo
   `jasontitus/loopedqwen-next` license is unconfirmed. Verify before any port (P10 is eval-first anyway).
4. **Our Qwen4 HF pin.** Upstream re-pinned unsloth Qwen4 to `85a51187d937d87d799be9a10fa30732ee31432c`
   (`44e27e9d3`). Should we align our pin, and does that change any measured row?
5. **DFlash2 head quant.** Their data (Q8_0 drafter AL 3.24-3.56 vs Q4_0 1.82-2.59) questions our
   `df2_head_q4` default. Worth an A/B on 9070 XT before P6 lands.
6. **NUMA thread cap.** Do we cap the expert-pool thread count to a NUMA node on multi-socket hosts
   (`1baa58433` class)? We pin workers but the default count's NUMA cap is unverified.

## 7. Bottom line

The window is dominated by upstream catching up to our QFN engine (PleReader, PLE prefetch, worker
pinning, batch-mtp, cache-bias routing, pipelined staging, multi-row AVX2, kernel row tables — all
**AH**) and by defect fixes in shared code (**P7** audit). The genuinely new, portable value is the
**fusion set (P1)**, **tiled QSA (P2)**, **BasinKV (P3)**, the two **HIP GDN** items (**P4/P5**),
**draft-head acceleration (P6)**, and the staging **gather (P9)** — with the **9070 XT + BasinKV**
benchmark (`4b1adf73f`) as the strongest single piece of evidence, because it is on our exact GPU.
Nothing in the window is license-blocked; everything portable is MIT, and the credit pattern exists on
the unmerged X13 branch (its `NOTICE.md:12-15` credits PolyStrata) - a port adds it the house way.