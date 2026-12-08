Verdict: FIX-FIRST

# Review - REPORT-up-poly-1207.md (up-poly-1207, PolyStrata upstream intake survey)

Reviewed `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` (= commit `24c790e68`, single file
`REPORT-up-poly-1207.md`, +403 lines) against `PLAN-up-poly-1207.md` and `REVIEW-BRIEF.md`. The plan is
report-only ("REPORT ONLY - no code changes"), so the code criteria are vacuous and pass: no code changed,
behaviour with any feature OFF is byte-identical by construction, no locks/threads/stdout touched,
`serve/qfn_engine.py` untouched (the diff names only the report), no test module is plan-named and none ran,
no build and no GPU used (this review ran only read-only git/grep over the worktree and `scratch/`).
Commit hygiene is clean: named-path commit of the report alone, no attribution lines, `scratch/` stays
out of git (`.gitignore:22`), no secrets, no repo-external path in the commit (the `/data/llm/ref/polystrata`
mention documents unreachability, it was not read).

The report is thorough and the large majority of its claims verify (see "What checked out" below). But it
contains six factual errors - one wrong classification on a false premise about our own tree, one
self-contradictory rationale, two false origin claims contradicted by our own commit attributions, an
inverted VRAM-economics claim inside top-10 item P6, a wrong commit count with two window commits left
unclassified (the plan: "for each item decide ..."), and a false premise in the license section about the
tree under review. These are small, localized fixes (roughly six line edits plus two table rows and a count),
and the top-10 ranking itself survives every correction - but this report is the intake record later tasks
will cite (it leans on the n4/X13 records the same way), so the false claims must land corrected before it
is accepted. Hence FIX-FIRST, not a rejection.

## Findings by severity

### HIGH

**H1. `26971b106` misclassified NA on a false premise - we do ship NVFP4 weights and have the CPU kernels.**
`REPORT-up-poly-1207.md:238`: "NVFP4 four-row AVX2 | NA | we ship no NVFP4 weights; compare note". False:
`docs/INKLING2.md:27` - Inkling-2's shipped weights are "experts NVFP4 (layers 0-39: e2m1 x e4m3 per 16 x amax
/ 2688 per expert) and MXFP8 (40-47)"; and our tree carries NVFP4 CPU decode kernels: `src/ik2/ik2_cpu.hpp:3`
("NVFP4 experts only (AVX-512 F / BW, or AVX alone on a CPU without AVX2 / FMA ...)"), `:41-42`
(`nvfp4_rows(W, K, r0, r1, x, out)`), `src/ik2/ik2_lane.cpp:585-586` (`nvfp4_512` / `nvfp4_256` lanes).
Upstream `26971b106` is "NVFP4 four rows against one activation row (AVX2, AVX-VNNI), the same bits" - a
multi-row variant of exactly this capability. Correct class: AH (+ compare their 4-row/AVX-VNNI shape against
our `nvfp4_256`/`nvfp4_512`), not NA. As written, a future reader skips a relevant comparison on a false
fact about our own catalog.

**H2. `3137bc98b` row's rationale is false and self-contradicting (wrong template, wrong line).**
`REPORT-up-poly-1207.md:235`: "our Flash-Next template is no_think/low/high/max (`serve/frontend.py:85`)".
`serve/frontend.py:84-85` is the **Hy4-flash** template comment ("reasoning_effort no_think / low / high / max"
- Hy4's levels, cf. `serve/frontend.py:231,299`). Qwen3.8-Flash-Next runs Qwen's own template, whose levels are
**xhigh / high / low / off**: `tools/qwen4/chat_template.jinja:99-100` ("Supported efforts are xhigh, high, low
and off"), `docs/MODELS.md:452-453` (Flash-Next section: "the levels are xhigh / high (its default) / low /
off"); `tools/maya_quants.py:48-50` ("its template's default effort xhigh"). Upstream's own `3137bc98b` body
says "xhigh is that template's own default level". The NA verdict is right (we already have xhigh), but the
stated reason, taken literally, would mean Flash-Next lacks xhigh - which would make the commit a PORT
candidate, not NA. Fix the clause and the anchor (the second half, `serve/qwen4_encoding.py:127` xhigh, is
correct).

### MEDIUM

**M1. "we are the origin" (x2) is false - our own history and upstream's both contradict it.**
`REPORT-up-poly-1207.md:257` (`0794bc505` --ple-direct) and `:315` (PR `473` qwen4-metal-ple-direct) claim we
are the origin of the direct PLE reader. Contradicted by:
- our tree: `engines/qfn/src/ngram/ple_reader.cpp` was **added** 2026-12-06 in `2f623acc5` (bl31 step 2), and
  hardened in `e1fbec213` as a **port from Basalt** ("Ported from Basalt (jesdga95/basalt, MIT ...), commit
  ce7c648a ...; attribution also in NOTICE.md"); `g_ple_prefetch` (`engines/qfn/src/kernels/ngram.cpp:37`)
  entered with the Strata import `4f780fe71` (2026-11-18, present at import) - i.e. from Strata, the common
  ancestor both trees credit (`NOTICE.md:3-4,7`), not from us.
- upstream: their `PleReader` predates ours by months (oldest `-S PleReader` commit `01529aaa8`, 2026-09-24,
  their Flash-Next engine); `0794bc505`'s body says the Direct reader is "the Direct reader the Flash Next
  engine uses for its own PLE" and "The reader is PR #440's (closed)".
The AH classifications stand (we have the pieces - anchors verified); the origin claim does not, and it
matters for the credit culture the report's own license section invokes. Fix both rows.

**M2. P6's evidence row mislabels its numbers and inverts the VRAM economics of a top-10 item.**
`REPORT-up-poly-1207.md:130-131`: "+22% RU, +7% JA MTP acceptance; ... VRAM 152 MiB (copy) / 116.8 MiB (Q4
head) saved". Against upstream bodies:
- `ef3f90eab`: "+22%" (Russian 84.78 vs 69.29) and "+7%" (Japanese 81.83 vs 76.25) are **decode tokens/s**,
  not MTP acceptance; and the 2-bit head "costs 152 MiB of VRAM, which English text gets nothing for" - a
  **cost**, listed here as a saving. P6's stated motivation includes "VRAM headroom on 16 GB cards", so an
  inverted cost/saving claim misleads exactly where the item is weighed.
- `9fb8d0ce0`: 116.8 MiB is the packed Q4_0 draft-row **size** ("116.8 MiB for 106K rows vs 170.3 MiB Q6_K /
  220.6 MiB Q8_0") - the saving versus those alternatives is 53.5/103.8 MiB, not 116.8 MiB.
The DFlash2 round -17-19% figure is correct. Fix the row's wording.

**M3. Commit count wrong; two window commits unclassified (plan requires every item classified).**
`REPORT-up-poly-1207.md:15` ("75 commits since 2026-12-02"), `:196` ("3.1 Commits (75, ...)") and commit
`24c790e68`'s message ("Classify all 75 commits") - the window holds **76** commits: `scratch/simplexai-
labs_PolyStrata.commits.txt` has 76 lines and its hash set equals `git -C scratch/polystrata log
--since=2026-12-02 --pretty=%h` exactly (76 = 76, empty diff). The 3.1 table carries 74 rows: `5c04b6554`
("[TUI] fix CI hipBLASLt expectation, Windows timing/isolation flakes" - would be NA) is **missing
entirely** (0 mentions in the report), and `7ad625e40` (RX 6700 XT poly.11 rdna2 bench) has **no table row**
(mentioned only in passing at `:187`). Neither is top-10 material, but the plan says "for each item decide
ALREADY-HAVE / NOT-APPLICABLE / PORT / IDEA" and the report's own completeness claim fails. Add both rows,
fix the counts (75 -> 76 in all three places).

**M4. License section's credit premise is false on the tree under review.**
`REPORT-up-poly-1207.md:41-42`: "NOTICE.md already credits PolyStrata for the X13 ports, so the credit
channel exists". On dev/HEAD, `NOTICE.md` has **zero** mentions of PolyStrata/simplexai (verified:
`grep -c -i 'polystrata\|simplexai' NOTICE.md` = 0). The credit exists only on the **unmerged** X13 branch
(`saguaro/q1-x13-qfn-poly-gains` NOTICE.md:12-15), as the report itself notes at `:348` ("X13 is unmerged").
A porter following section 1 on dev finds no credit channel. Reword to "the X13 branch's NOTICE.md carries
the credit (unmerged); a port should add it the house way".

### NITS

**N1.** `REPORT-up-poly-1207.md:38-39` and `:96-97`: "76-87 tok/s decode" for `4b1adf73f` is selective - the
controlled sweep's decode spans 54.3-86.9 tok/s including the no-draft 8K arm (54.3) and mtp_8k (62.4)
(`scratch/polystrata/docs/bench-results/2026-12-04-community-rx-9070-xt-qwen4-35b-a3b-ud-iq4-xs/README.md:70-81`);
76-87 matches only the MTP arm at >=32K (76.2-86.9); agent-session decode reaches 97.0-117.1 (`README.md:51,59-66`).
The prompt range 578-2409 does span the full sweep, and 8/8 NIAH / 13.7-14.3 GB / 505K all verify. Qualify
the decode range ("MTP decode 76-87 at 32K-505K") or give the full range.

**N2.** `REPORT-up-poly-1207.md:236-237`: the anchor "iq_avx2.cpp:13 multi-token row_dot" points at the
header comment about gathered decode; the multi-token `row_dot` is `engines/qfn/src/kernels/cpu/iq_avx2_rows.inl:82`
(included at `engines/qfn/src/kernels/cpu/iq_avx2.cpp:374,380`). Substance (multi-token AVX2 i-quant kernels)
is correct; re-point the line.

**N3.** `REPORT-up-poly-1207.md:265`: "serve/frontend.py:984,1523 partial-tag scanning" - `:984` verifies
(tag scanning inside parameter values); `:1523` is the streaming **value** `raw_decode` in `_stream`
(`serve/frontend.py:1521-1526`), partial-value handling, not tag scanning. The b0dfd3792 AH+I class stands;
tighten the anchor or the wording.

**N4.** `REPORT-up-poly-1207.md:109-110`: "house precedent n4/X13 measured GDN MMA at KL 0.00014, top-token
diff 1/20" - the numbers are real but are **PolyStrata's own measurements as recorded** in
`ROADMAP-polystrata.md:227-230` (branch `saguaro/q1-n4-polystrata-models`); X13 explicitly did not measure
gdn_mma (report `e90cb2478`: "gdn_mma ... compared, not duplicated"). Reword to "recorded in the n4 roadmap
from upstream's data".

**N5.** `REPORT-up-poly-1207.md:153-154`: the P8 anchor "generate.cpp:837,3372" covers `--batch-mtp` /
`SAGUARO_BATCH_MTP`; `SAGUARO_PIPED_MTP` is read at `engines/qfn/src/program/generate.cpp:6271,6275` (not
cited). Add the lines or drop the third name.

## What checked out (spot-verified, not exhaustive)

- **Scope/hygiene:** diff is the report alone; named-path commit; no attribution lines; `scratch/` gitignored;
  base/branch/VERSION as claimed (`ec20e9978`, `saguaro/q1-up-poly-1207`, VERSION 1.3.5-dev).
- **Deviation handling (report section 0) is sound and documented:** the plan's inputs `plans/q1/upstream-1207/*.txt`
  do not exist in the worktree (no `plans/` directory at all), and `/data/llm/ref/polystrata` is outside it;
  the reconstructed inputs are present and internally consistent - `scratch/polystrata` clone at HEAD `c297bf19c`
  (clean), 76-line commits file (hash set == git log, exact), 48-PR gh output (`scratch/gh-err.txt` empty),
  33 PR bodies across `scratch/prs-batch1..4.txt`, 781-line `scratch/commit-bodies.txt`, prior-intake copies.
  The n4 branch's `ref/polystrata` seed (`451e5f39a`) could not have served this window (docs+src only, no
  `.git`, bench-results through 11-28), so the fresh clone was the only viable path.
- **Our-tree anchors (all verified):** `model_family.hpp:22` (qwen4exp); `docs/MODELS.md:364+` (Qwen4 section);
  `qsa_select.cu:801/1193/1255` (block_scores_simt / block_scores_multi_body); `qsa_prompt_attn_qwen4.cu`
  (3-line SAGUARO_KGEO_QWEN4 spec); `prefill.cpp:225-290` (the quoted "next layer's experts arrive during its
  attention half" sits at ~:274) and `:1031` (grouping tables); `expert_source.cpp:660` (sched_setaffinity) and
  `warm_scored:1115` (within the cited 1079-1148); `ngram.cpp:37` / `:345` (kernels/ngram.cpp);
  `generate.cpp:837,3372`; `route_prior.cu` (SAGUARO_ROUTE_PRIOR + arXiv 2412.00099); `kv_q8.cu`;
  `hipblaslt_tuning.hpp`; `gdn_chunk_sm75.cuh`; `fused_gr_qwen4.cu` / `gdn_conv_fuse.cu` / `native_mmvq.cu`
  (PDL) / `native_bf16.cu` (PDL); `dflash2.cpp` / `dflash2.cu` / `df2_head_q4` / `dvocab_`;
  `cudaHostGetDevicePointer` at `tests/hip/prefill_native_batch.cpp:203` and `tests/core/host_graph_launch_test.cu:24`;
  `native_qsa_score.cu` llama.cpp MIT header; `metal_compat/` (no cuda_fp16.h shim); no O_TMPFILE; no JsonVal
  in dflash2; `serve/logit_bias.py`; `gguf_reader.cpp`; `pool_affinity_linux.hpp`; `numa_cpus.hpp` /
  `numa_place.cpp` (no stay_near); `saguaro.py:6296` (no-MTP warn, decoding without it); X13 commits
  `7eed2f5d3`/`f95fa719c`/`4f4e4ecc8`/`f7460a274`/`e90cb2478` all on `saguaro/q1-x13-qfn-poly-gains` with the
  claimed content; n4 `507555673`, gemma4 `6c4d24942` (section 2A) exist.
- **Upstream evidence (all verified against `scratch/polystrata`):** LICENSE MIT + both copyright lines;
  `4b1adf73f` README (8/8 NIAH, 13.69-14.28 GB, 505K, prompt 578.8-2409.7); `316008cc7` (+19-33% title,
  12/12 bit-exact, 4090 D); `ebd4158ae` (16/41 UD-IQ2_XS layers slot%16==8); `9fb8d0ce0` (106,299 tokens,
  -17-19% DFlash2 rounds, 116.8 MiB Q4_0); `ef3f90eab` (2-bit head; the RU/JA numbers - see M2); `dbfda7b9d`
  (678-line `qwen4_loop.hpp`, LCB 48.33->66.67, AIME 86.67->93.33, MIT adapter, RFC present); `44e27e9d3`
  (pin 85a5118...); `25c777690` (refuses non-CUDA and pre-SM80); `486788442` (outside==0); `d72af6801` (PLE
  warmer; we have none - verified); `a70c1009a` (Coder +46.1/+53.3% decode, 32K -14.3%, RAM experts);
  `9cc168693` (262K); `eb5ff835a` (tag race / validate_taps / kRing); `0794bc505` (direct_file_bytes);
  `811d80deb`/`8161c2835`/`740d1459f` subjects; BasinKV clean-room (BASINKV.md:161-163, basinkv.cu:5-6).
- **PR evidence:** 563 (+19.5/20.7% at 157,755 tokens; 478,841-score bit test), 558 (770.7->389.9 ms; +1.8%;
  same MD5 9E39D350), 538 (+12% RX 5700 XT), 570 (at_rows/step_h_/moe_card when card_rows>buf_rows), 545
  (_system_turn_end multi-system-turn), 519 (hip_unsloth_wmma.hpp is theirs; gfx1200/1201; gdn_mma.cu from
  llama.cpp PR #29353), 500 (Metal BasinKV, 16 GB M4), 557 (--basinkv-qsa, draft), 569 (3.28x M4 64K batch-4),
  411 (+9-13% RTX 3070 Ti Laptop), 336 (KL 0.0166), 520 (two-layers-ahead, WIP, no gain on their machine),
  562 (TTRACE, /v1/trace), 546/547 (RDNA1 defaults +1.8/+2.4%), 543 (2.2x), 571/551/521 (evidence).
- **Completeness of the PR table:** all 48 open PRs classified; table PR set == prs.txt set exactly (both
  directions empty). Commit-table hash set is a subset of the window set (no fabricated hashes).

## Tests / GPU

The plan names no test module (report-only task), so none was run - correct per the brief. This review used
no GPU, no builds, no engine, no nvidia-smi. The manager-side card-test list in REPORT section 5 concerns
future ports of the top-10 items, not this report; it is unaffected by these findings.