# REVIEW-RESULT.md - the 1.3.11 CHANGELOG section against the code (review-1311-changelog)

Base: int-1311b (v1.3.11-rc1, HEAD 2b17107757). Range reviewed: `git log v1.3.10..HEAD` (83 commits).
Method: read-only - git log / git show / git grep / file reads. No build, no test run, no GPU. `ref/` is
absent from this tree (the plan's "and ./ref/ if present" - it is not present), so the provenance cites
that point at `ref/*.log` and `ref/issue-*.md` are NOT tree-verifiable; they are flagged below, not failed.

## Verdict

**MERGE-WITH-NITS.** All nine bullets of the `### Saguaro 1.3.11 (unreleased)` section (CHANGELOG.md:22-157)
are TRUE against the code at HEAD - every mechanism, file, symbol and test the bullets name exists and does
what the bullet says. Three things need attention before the final section:

1. **One user-visible change has NO bullet:** the `q1-hip-batch-fault-226k` core fix (5a6ade5747, merged
   5c252087d0) - a fatal-GPU-fault fix on HIP/RDNA4 - is in the release with no CHANGELOG bullet. Add one.
2. **A person's name is in the section:** "(Ken 12-16)" at CHANGELOG.md:76 (bullet 4). Remove or rephrase.
3. **The rc label is stale:** the heading says "(unreleased)" but VERSION is `1.3.11-rc1` (the rc1 commit
   2b17107757 set VERSION and left the heading). The heading needs the rc/final label at release.

Plus two small factual nits (the "319 retries" count, the "three setup-test modules" phrasing) and the
unverifiable-in-tree speed evidence (bullets 1, 8, 9 cite measurements whose logs are not in the tree).

## The table (bullet -> commits -> code evidence -> verdict)

| # | Bullet (CHANGELOG line) | Commits | Code evidence at HEAD | Verdict |
|---|---|---|---|---|
| 1 | Tesla P40 dense FP32 min T per Qwen4 shape (24-34) | d24486e27d, ad8b6a8513, 16a8a61f50; merged 05ed1d581e | `engines/qfn/src/prefill/gemm.cu:1088-1097` (kQwen4 gate: qkv/query 8192x2048 -> 640, gate 4096x2048 -> 768, out 2048x4096 -> 8192; old 256/512/4096 in the d24486e27d diff); Flash-Next 2560-col branch unchanged `gemm.cu:1099-1101`; env overrides `gemm.cu:1072-1080` (SAGUARO_DENSE_F32) + `engines/qfn/src/core/nv_defaults.cpp:75` (SAGUARO_SM61_DEFAULTS=0 takes the table off); parity `engines/qfn/src/prefill/gemm_f32_parity.cu:72-73` (new first-T); test `tools/test_dense_f32_thresholds.py:55-56` | TRUE |
| 2 | Fixed: setup could not be re-run on a single-card HIP install (35-53) | db338a05f1, 02f6b3c73c, 8c5e8a5354, c9083f2a0f, 12fcab0a40, 335d3a9997, 6e67c78e70; merged 9037982383 | `saguaro.py:2338-2351` (keep_config_gpus: `is None` not truthiness :2347, single-card -> `a.gpu` int :2348-2349, several -> `a.gpus` :2350-2351); HIP picker `--gpus` branch + refusal `saguaro.py:1855-1863`; kept-reserve notice `saguaro.py:1534-1566` (keep-list guard :1549-1554, silence when equal :1561-1562, apply_flag=None for Ling :1563-1564); six wirings :6148 (GLM), :9729 (DeepSeek), :10120 (ERNIE), :10690 (MiniMax), :13655 (Hy4), :14859 (Ling, apply_flag=None); Ling APU RAM-based reserve `saguaro.py:14763`, :14856; 3072/512 rule `saguaro.py:1501-1503`; seven test modules all present | TRUE |
| 3 | Monitor context bar's red unbacked tail (55-73) | 0bfd97f6bb, 9dd703f760, bdebc74bfa, 4b228f3bc4, 869b7a0759, b773f14058; merged 8febc176ba | `serve/server.py:6462-6494` (_context_unbacked: need=HMEM whole :6479-6480, held=HMEM pinned :6486-6487, room=MemAvailable-4GiB+KMEM givable :6483-6493, bytes=max(0,(need-held)-room) :6494); headroom `server.py:309` (4<<30); `context.unbacked` `server.py:6601`; Prometheus `server.py:6843-6849`; UI `serve/web/monitor.js:452-468` (right-anchored tail, hover title :468), `serve/web/monitor.css:156-158` (.sbar--tail, in-use z-index 1 over tail 0) | TRUE |
| 4 | Red Monitor notice + /health over_allocated (75-85) | 5b6e019b01, 7395dc018c, e359ce4aca, b93fdf6858; merged 871568f146 | notice `serve/web/monitor.js:128-139` (text :138 matches the bullet's quote), role=alert `monitor.js:167`, above the first card `monitor.js:1311`; /health `serve/server.py:10321-10345` (over_allocated :10343, unbacked_need_bytes/unbacked_room_bytes :10344-10345) | TRUE (name flag: "(Ken 12-16)" at CHANGELOG.md:76) |
| 5 | Fixed: a request whose memory can never come could wait for ever (87-96) | 654ed1549e, fcb6b02cd6, d07d9fa2c3; merged b8fc09379c | `serve/qfn_engine.py:2424` (room_idle), :2803 (ROOM_IDLE_REFUSALS_MAX=2), :2865-2880 (count + the clear error carrying count/marker/prompt tokens/context), :2886 (wait log line says the bound N/3), :2904 (a running end resets the count); 1.3.10's "memory refusal is gone" confirmed in the 1.3.10 section (CHANGELOG.md:172) | TRUE (nit: "319 identical retries" - the review 5e727bf276 NIT-1 found the ref log carries 329; ref/ absent so not re-checkable here) |
| 6 | Fixed: a running answer is never ended for memory (98-108) | 4123239f68, 7fcf930dba, 81818c2481, 325c688f05, 62fe4e4c75, d980c1964c; merged eb7723d31f | `engines/qfn/include/strata/program/grow_wait.hpp:43-52` (decide(): length keeps its end :46, VRAM always waits :47, the one impossible case ends before output :50-51, mid-answer waits :50); wiring `engines/qfn/src/program/generate.cpp:18717` (slot_grow_or_end), :18771 (decide), :19025 (slot_yarn), :19059-19064 (the YaRN wait); tests `engines/qfn/src/program/grow_wait_test.cpp`, `tools/test_grow_or_wait.py` | TRUE |
| 7 | Metal: the load-time context check runs on the Mac too (110-125) | 408765821d, 3b0a459075, a5374e95e5, bd93eb4123, 7e3ba3cca8; merged bce3e137d6 | `engines/qfn/metal/src/engine/ctx_check.h`; `engines/qfn/src/program/generate.cpp:5` (include), :12787-12797 (metal_ctx_check), :17344-17408 (the HMEM/KMEM gauges on Metal); test `engines/qfn/metal/tests/ctx_check_test.cpp:32-59` (30.4 GB / 17.8 GB / 355319 cells); CI `.github/workflows/macos.yml:183` (the qfn-metal job runs ctx_check_test) | TRUE |
| 8 | Metal: an idle conversation's K/V gives way; a parked slot gives back its capture (127-142) | 71a5ac6e76, 114e782fc6; merged 4f84ea4a1e | `engines/qfn/metal/src/engine/window.cpp` + `arena_budget.h` (kv_idle_give / kv_take_cap, 71a5ac6e76), `engines/qfn/src/program/generate.cpp` (the SAGUARO_GPU_METAL give-way, +69 then +4), `engines/qfn/include/strata/program/vram_park_pick.hpp`, `engines/qfn/metal/tests/arena_budget_test.cpp` (+14); BIDLE `generate.cpp:24696`, :24750 | TRUE (measured M2 Max figures are the coder's; evidence not in tree) |
| 9 | Two mismatched NVIDIA cards run --peer-device instead of the layer split (144-157) | 48c5d92f14, bc66db4cf4, 28d0bbd88d, 1aebd21068; merged 211fe52d47 | `tools/qfn_fit.py:541-542` (PEER_MISMATCH 0.60 / PEER_MIN_EXPERT_GIB 1.0), :545-558 (peer_pair: one card / three+ / equal / unread VRAM -> None), :561-566 (peer_holds), :569+ (split_args_out); QFN writer gate `saguaro.py:11661-11668` + `--peer-device 1` :11715; Qwen4 writer gate `saguaro.py:12491-12500` (not dense, cuda, profile) + `--peer-device 1` :12565; no_peer `saguaro.py:11826-11827`; engine peer path `engines/qfn/src/core/peer_experts.cpp:55` (p2p_copies_data probe, host route fallback); tests: PeerTier in `tools/test_qfn_fit.py:668` (6), `tools/test_setup_qwen4.py:1809` (8), `tools/test_setup_qfn.py:3322` (4) = 18 | TRUE (nit: "the three setup-test modules" - one of the three, test_qfn_fit.py, is a fit unit-test module, not a setup-test module) |

## Flags

### F1 - a user-visible change with NO bullet (the one real gap)

`q1-hip-batch-fault-226k`'s core fix (5a6ade5747, merged 5c252087d0 as int-1311a merge 2) is in
v1.3.10..HEAD with no bullet. It is user-visible: it fixes the mortar 9070 XT (gfx1201, ROCm 7.1) fault
where a batch window over a 226K-cell slot read a VMM address the session had given back - "unspecified
launch failure", then signal 11, "the card was dead to any HIP program until a reboot". The int-1311a
report (742c3ec1aa) confirms merge 2 took the core only and no bullet was extracted for it (the branch's
*grow* half was skipped, not merged, so it is not in this range). **rc2/final needs a bullet for it.**
Draft text below (D2).

### F2 - a person's name in the section

CHANGELOG.md:76 (bullet 4): "it is flagged (Ken 12-16)". The p40 branch's own report noted its bullet went
in "no names"; this one carries a name. Remove "(Ken 12-16)" or rephrase to "the 12-16 decision". (The
older, already-released sections also carry "Ken" - out of this review's scope.)

### F3 - the rc label

The heading is `### Saguaro 1.3.11 (unreleased)` (CHANGELOG.md:22) but VERSION is `1.3.11-rc1` (the rc1
commit 2b17107757 "Saguaro 1.3.11-rc1 (prerelease): VERSION, the 1.3.11 CHANGELOG section above 1.3.10").
The heading's "(unreleased)" is stale for an rc1 tree. `serve/test_update.py:112-119` pins only the numeric
part (VERSION split on "-" vs the heading's number), so the test passes either way - the label is a
release-owner decision. For rc2/final the heading should carry the rc/final label. (Bullet 8's "rc4 1811 s"
is a reference to the 1.3.10-rc4 comparison build, not an rc label for this release - fine.)

### F4 - speed claims: measured, but the evidence is not in the tree

Every speed figure in the section is attributed to a measurement (none is an unmeasured claim):
- Bullet 1: the reporter's 2x P40 table (issue #16) - gate -16 % at 512, out -12 % at 768, +6 % to +13 % at
  8192, bitwise above T 128/256/512. Source `ref/issue-16-thresholds.md` - **absent from this tree**.
- Bullet 8: the coder's M2 Max 32 GB run - long_ctx_check PASS 6/6, K/V 12.1 -> 5.1 GB, lone chat 40.2/44.8
  vs 41.3/45.2 tok/s. Source: the commit messages (71a5ac6e76, 114e782fc6) - **no log in the tree**.
- Bullet 9: Paul's box (P40 24 GB + GTX 1080 8 GB) - reads 768/752/719 -> 1071/1084/1019 (+39-44 %), decode
  66.5/53.8 -> 64.6/59.8, 10240 experts (9152 + 1088). Source `ref/paul-layer-split-run.log` /
  `ref/paul-peer-device-run.log` (cited at `tools/qfn_fit.py:532`) - **absent from this tree**. The
  arithmetic checks out (768->1071 = +39.5 %, 752->1084 = +44.1 %, 719->1019 = +41.7 %; 9152+1088 = 10240).

These are measured claims, not unmeasured ones, so they are not WRONG - but a reviewer cannot re-verify
them from this tree because `ref/` is absent. The release owner should keep the ref logs with the release
or soften the figures to "measured on a 2x P40 / on an M2 Max / on a P40 + 1080 box" without the exact
percentages if the logs are not retained.

### F5 - two small factual nits

- **N1 (bullet 5, CHANGELOG.md:91):** "319 identical retries in the fake engine's log". The wait-forever
  review (5e727bf276, NIT-1) found the report's "319" against a `ref/fake-requests.log` that carries 329
  identical lines. The bullet inherited the report's count. `ref/` is absent here so it cannot be re-checked;
  the review's count (329) is the better figure. Correct to 329 (or drop the exact count).
- **N2 (bullet 9, CHANGELOG.md:156-157):** "the three setup-test modules' `PeerTier` classes". The three
  PeerTier classes live in `tools/test_qfn_fit.py` (a qfn_fit unit-test module), `tools/test_setup_qwen4.py`
  and `tools/test_setup_qfn.py` - only two of the three are setup-test modules. Rephrase to "the three
  modules' `PeerTier` classes" or name them.

## What rc2 will need (the five queued branches)

Read from each branch's own CHANGELOG diff (`git show <branch>:CHANGELOG.md` / the branch's CHANGELOG
commit). None is merged into HEAD yet.

| Branch | CHANGELOG bullet on the branch? | What it is | rc2 needs |
|---|---|---|---|
| `saguaro/q1-sm61-q8rows1-off` | YES (6bac3bf328) | the sm_61 defaults table drops `SAGUARO_SM75_Q8ROWS1` (issue #16): the reporter's 2x P40 A/B has it off at +1.8 % code / +3.3 % file edit / +1.1 % prose / +1.4 % JSON, reads within ~±1 %, so the row leaves the table and the rule is opt-in on a P40 again; KQ_SPLIT / EXPERT_V2K stay (neutral); the sm_75 table unchanged | the drafted bullet (D3), merged under the 1.3.11 heading (its base already has `### Saguaro 1.3.11 (unreleased)` at line 22, so it merges clean) |
| `saguaro/q1-root-ckpt-batch` | YES (236db76e5e) | Fixed: every new chat on the batch path re-read the system prompt (issue #26) - 1.3.10's root-checkpoint fix ran on the solo path only; the batch admission now computes the root with the solo path's read-side scan (`root_scan`, `root_boundary.hpp`) and saves it on both read paths | the drafted bullet (D4); its base also has the 1.3.11 heading at line 22, merges clean |
| `saguaro/q1-bench-gen-batch` | NO | Fixed: `./saguaro.sh --bench` stops on QFN (issue #18) - the bench wrote `GEN <n>` straight to the engine, which refuses GEN n>1 (every multi-token request decodes in a batch slot, `BGEN`); Session.gen now takes the batch path when the start said `batch_slots=` and n_new > 1; output format untouched | **a NEW bullet** (D5 - drafted below); its base is old (`### Saguaro 1.3.10-rc4 (unreleased)`), so the bullet must be inserted under HEAD's 1.3.11 section at merge |
| `saguaro/q1-port-spec-pipe` | YES (7429299ad6) | New opt-in `SAGUARO_SPEC_PIPE=1` (port of issue #17, code by StrikeDeader's LLM, tested on 2x P40 only - "a lead, not a claim"): while one conversation decodes alone on a two-card layer split, the first card starts the next window from guesses while the second finishes the current one; default off; the author's figures (+12-14 %, up to +65 % copied, +1-4 % prose) are disclosed as unconfirmed | the drafted bullet (D6); **its base is old** (`### Saguaro 1.3.10 (unreleased)`, a different heading structure), so the bullet must be re-inserted under HEAD's 1.3.11 section at merge. The bullet carries a contributor credit ("StrikeDeader") and unconfirmed figures - both disclosed in the text; keep the disclosure |
| `saguaro/q1-stop-save-backlog` | NO | test-only: `stop_save_backlog_test.cpp` (+304) and a CMakeLists entry - a fake engine replays 620 short requests on the session folder alone (CPU only). No production code, no user-visible change | **no bullet needed** (test-only). Its base is old (`1.3.10-rc4`); if a note is wanted it goes under the 1.3.11 section, but a test-only branch normally carries no user-facing bullet |

So rc2's final section needs: the 9 current bullets (with F2/F3/N1/N2 applied) + the missing 226k bullet
(F1/D2) + the four rc2 bullets above (D3-D6). stop-save-backlog adds none.

## Draft - the final 1.3.11 section text

Plain, measured claims only, no em dashes. Bullets 1-9 stay as they are in CHANGELOG.md:24-157 except for
the two corrections below; the new and rc2 bullets follow. (The release owner assembles the section; the
existing nine bullets are not reproduced here to avoid transcription drift - only what changes is given.)

**Corrections to the existing nine:**
- C1 (bullet 4, CHANGELOG.md:76): delete "(Ken 12-16)" - the sentence reads "A config is never refused for
  over-allocated context - it is flagged." (or "...it is flagged, by the 12-16 decision.")
- C2 (bullet 5, CHANGELOG.md:91): "319 identical retries" -> "329 identical retries" (the review's count
  against ref/fake-requests.log; or drop the exact count: "hundreds of identical retries").
- C3 (bullet 9, CHANGELOG.md:156-157): "the three setup-test modules' `PeerTier` classes" -> "the three
  modules' `PeerTier` classes (`tools/test_qfn_fit.py`, `tools/test_setup_qwen4.py`,
  `tools/test_setup_qfn.py`)".
- C4 (heading, CHANGELOG.md:22): at rc2/final, replace "(unreleased)" with the rc/final label to match
  VERSION (e.g. "### Saguaro 1.3.11 (rc2)" or the final date).

**D2 - the missing bullet (add after bullet 9, or in fix order):**

```
- **Fixed: a batch window over a long-context slot no longer faults the card on HIP (the 226K-cell mortar
  fault).** The batch window's backed-cells bound covered the slot's K/V ring alone, but a window over a
  streamed (--kv-resident) slot indexes, by the same cell, the device follow state's page table and pooled
  indexer keys, the RoPE rows it rotates positions through, and the pinned host copy - each a VMM range whose
  mapped prefix a trim or give-way can pull back on its own. A row inside the ring but past one of those
  arrays' mapped prefix read a VMM address the session had already given back: the illegal memory access the
  slot_cells check exists to catch, which on an RDNA4 card under a batch window is the sticky "unspecified
  launch failure" that leaves the card unusable until a reboot (seen on a 9070 XT, gfx1201, ROCm 7.1,
  --batch 2, --kv-resident 32768, one 226K-cell decoding slot beside a 60K prompt read). The bound is now
  `batch_row_bound(slot_cells, session_backed_cells)` - the smaller of the ring and the session's
  `session_backed_cells`, the fewest cells all of those arrays are backed for at once; a healthy slot has them
  equal, so the bound is unchanged there, and a ring grown past a lagging follow/rope/host prefix is now
  refused by name (the window is refused, the card is not faulted). The solo read path already ran inside the
  full bound. The decision is the pure header `strata/core/batch_rows.hpp` with the CPU test
  `batch_rows_test`; the card repro is the manager's.
```

**D3 - rc2, sm61-q8rows1-off (already drafted on the branch, 6bac3bf328):**

```
- **Tesla P40 (sm_61): the defaults table no longer turns on the dense Q8_0 one-row GEMV rule
  (`SAGUARO_SM75_Q8ROWS1`, issue #16).** The rule - sm_86's one row per block for the dense Q8_0 GEMVs at
  `n_out >= 2048` - went into the sm_61 table in 1.3.10 marked not yet measured on a P40. The reporter's A/B on
  2 x P40 (Qwen4 Q8_0, one switch off at a time, identical text, writing tok/s) has it off at +1.8 % code,
  +3.3 % file edit, +1.1 % prose, +1.4 % JSON, reads within about ±1 % - so the row leaves the table and the
  rule is opt-in on a P40 again: `SAGUARO_SM61_Q8ROWS1=1`, or an explicit `SAGUARO_SM75_Q8ROWS1=1`
  (`dev_class()` still reads it on sm_6x). The same A/B has `SAGUARO_KQ_SPLIT` and `SAGUARO_EXPERT_V2K`
  neutral on writing, so both stay in the table. The sm_75 table is unchanged - a T4 keeps the row as part of
  `SAGUARO_SM75_STACK`. Tests: `nv_defaults_test` and `arch_kernel_map_test` pin the five-row sm_61 table and
  the row's absence from it.
```

**D4 - rc2, root-ckpt-batch (already drafted on the branch, 236db76e5e):**

```
- **Fixed: every new chat on the batch path re-read the system prompt (issue #26).** 1.3.10's root-checkpoint
  fix ran on the solo prompt path only, and the server sends every request through a batch slot (even at
  `--parallel 1`) - the batch admission's prompt read saved no root checkpoint at all, its one system-prompt
  checkpoint being the message boundary's, which needs the prompt at or past 8,192 tokens. A client whose system
  prompt is under that floor (the reporter's 6.3K: the header, 3 tools and the client's system) got "0 reused" on
  every new chat: the segment encoder's trailing generation-prompt turn puts the batch turn checkpoint after the
  question, so it is not a prefix of the next chat either. The batch admission now computes the root with the
  solo path's read-side scan - one shared helper (`root_scan`, root_boundary.hpp), the same
  `SAGUARO_CACHE_ROOT_RUN` switch, the same `--prompt-cache-root` floor - and saves it on both of the admission's
  read paths (the reader thread's and the pieces'), the slot keeping it across chats like the message / turn
  checkpoints; the retention policy already pinned that position (`root_length` reads the same switch), so the
  saved root is the pinned one. The 8,192 floor is untouched - the per-message checkpoints keep their own rule -
  and a prompt past the floor gets the checkpoint it had, now as the pinned root; `SAGUARO_CACHE_ROOT_RUN=0`
  restores the first-boundary scan (the switch's solo semantics), which on the reporter's 6.3K prompt saves
  nothing (the first boundary is below the 2,048 floor) - today's batch path unchanged. Tests: the new
  `root_batch_test` (CPU only, 20 checks - the reporter's 6.3K / 10K shapes, the second chat continuing from the
  root where today's chain reuses 0, the switch's two semantics, the save / pin agreement); `root_boundary_test`
  and `conv_cache_test` re-run unchanged. The card effect (the re-read saved) is not yet measured.
```

**D5 - rc2, bench-gen-batch (NEW - no bullet on the branch; drafted here from 498c7bff85):**

```
- **Fixed: `./saguaro.sh --bench` runs QFN decode again (issue #18).** The bench's request path never moved
  with the engine: it wrote `GEN <n> ...` straight to the engine for the warm-up and the decode answers, and
  the QFN engine's serve loop refuses GEN n>1 - every request of more than one token decodes in a batch slot,
  `BGEN <slot> <max_new> ...` the way the server drives it. On 1.3.7 and 1.3.9 `--bench` stopped with "the
  engine refused a benchmark request: GEN: the solo decode loop is gone". Session.gen now takes the batch path
  when the engine's start said `batch_slots=` (QFN) and n_new > 1: it sends `BGEN 0 <n_new> ...` into a free
  slot and reads the answer off the engine's own lines in both shapes it answers in, and the output format -
  the console lines, saguaro-bench.txt, the result line, saguaro-bench.json - is untouched. `tools/ci/t1.py`
  rides the same path. CPU check against fake engines in both shapes; the card run is the manager's.
```

**D6 - rc2, port-spec-pipe (already drafted on the branch, 7429299ad6; keep its disclosures):**

```
- **New opt-in `SAGUARO_SPEC_PIPE=1`: while one conversation decodes alone on a two-card layer split, the first
  card starts the next window from guesses while the second card finishes the current one** (port of issue #17,
  code written by StrikeDeader's LLM and tested on 2x P40 only - a lead, not a claim; the reporter could not
  confirm what the code says). While the window runs on the second card, the first launches the next, made of the
  MTP drafts that cleared the gate (or the text after a long earlier match), supposing every row right; the verdict
  gates every row and the bonus token - all kept and matching keeps the window ahead, else the state rolls back
  (recurrence, indexer tail and the commit's block positions included - the author's own rollback bug, fixed here)
  and the real prefix commits. Acts only while one conversation generates; the start logs one line saying ACTIVE or
  not taken and why, and the batch summary counts the windows started ahead and kept. The author's figures (2x P40,
  UD-Q6_K): +12-14 % over 14 long requests with the text identical 14 of 14, up to +65 % on copied text, +1-4 % on
  prose. Tunables: `SAGUARO_SPEC_PIPE_ADAPT` (0: off; below the running draft-acceptance mean the window ahead
  takes the short mode), `_ROWS` / `_GATE` (4 / 0.69), `_ROWS_LO` / `_GATE_LO` (2 / 0.2), `_COPY` / `_COPY_ROWS`
  (6 / 8: the shortest match guessed from, and the rows copied text takes), `_CHAIN` (7: the drafts the drafter
  chains). Default off; the ported gate handles exactly two cards (a 4-card split says so at the start and does
  not run it); not yet measured on our stack.
```

**stop-save-backlog:** no bullet (test-only).

## Open questions for the release owner

1. F1: confirm the 226k core fix gets a bullet (D2) in rc2/final - it is a crash fix with no bullet today.
2. F3: the heading's rc label - "(unreleased)" vs VERSION `1.3.11-rc1`; set it at rc2/final.
3. F4: whether the ref logs (issue-16-thresholds.md, paul-*.log, fake-requests.log) are retained with the
   release; if not, soften bullets 1/8/9's exact percentages to the machine attribution alone.
4. N1: the "319" vs "329" retry count - correct to the review's 329 or drop the exact figure.
5. The two old-base rc2 branches (bench-gen-batch, port-spec-pipe, and stop-save-backlog) carry a
   `1.3.10-rc4`/`1.3.10 (unreleased)` heading structure; their bullets must be re-inserted under HEAD's
   `### Saguaro 1.3.11 (unreleased)` section at merge (sm61-q8rows1-off and root-ckpt-batch already match).