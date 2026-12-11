# REPORT-up-poly-1211 — Upstream intake survey: simplexai-labs/PolyStrata

Window: commits with committer date >= 2026-12-10T02:00:00Z (= 2026-12-09 18:00 PST).
Upstream main at survey time: `0903bdb96` (pushed 2026-12-11T16:58Z). 76 commits in window
(58 non-merge + 18 merge), 80 PRs updated in window, 60 PRs created in window.
Our tree: branch `saguaro/q1-up-poly-1211` at `cb90505ea7` (Saguaro 1.3.6-rc4).
Report-only run: no builds, no GPU runs, no tests (see §7).

## 0. Method, provenance, deviations

- The plan's inputs (`plans/q1/upstream-1211/simplexai-labs_PolyStrata.{commits,prs}.txt`) and
  the read-only clone `/data/llm/ref/polystrata` are not present/reachable from this worktree, so
  they were regenerated locally: `gh api` dumps and a fresh partial clone
  `scratch/polystrata-1211` (`--filter=blob:none --no-checkout`, `origin/main` = `0903bdb96`).
  All inputs live under `scratch/upstream-1211/` (gitignored). This is the same deviation the
  1209/1207/basinkv runs recorded.
- `gh` is authenticated (read-only use). Full PR bodies were fetched for every PR in the window,
  so the plan's "else judge by title" fallback was not needed. (`gh pr view --json stateReason`
  is not a valid field; merged/closed state came from the PR list dumps.)
- `ref/polystrata/` is a manager-seeded snapshot (docs through 0.2.7, `engine/src/poly/`) dated
  ~2026-12-03 — too old for this window; the fresh clone is authoritative for everything below.
- Do-not-repeat list checked: strata `9342 9285 9283 9282 9295 9333 9353 9323 9204 9372`,
  basalt `071a77177 0fe2b02ae`, maya `1672` — none of these numbers or hashes appear in any
  commit or PR body in this window (the only 4-digit ref found is `#4350`, already covered by
  the 1209 PR-605 row). They are other-repo items (Strata classic / Basalt / Maya); no PolyStrata
  overlap.
- None of the 49 commits classified in `REPORT-up-poly-1209.md` (its window >= 2026-12-07, clone
  main `3649b66fa`) appear among this window's 76 — the commit set is entirely new. However PRs
  578/585/586/587/606/607 were classified there as *open* and are now *merged*: those get status
  rows (§5), not reclassifications.
- PR 598 (1209's top-10 #6, tool-markup fix) was **closed unmerged** 2026-12-11T06:42:01Z with 0
  comments; the equivalent fix is on main as `b0dfd379` ("[Serve] catch inline malformed
  `<tool_call>` in ToolMarkupHold and dead_markup_tail", 2026-12-06, ancestor of origin/main).
  The port source for that idea is main, not the PR.
- Hardware of interest (plan): T4 sm_75, P40 sm_61, RX 9070 XT gfx1201 (HIP; AMD runs the CUDA
  codebase), Mac Metal M2. Upstream's "Apple9" class = M1–M4; our M2 is Apple9-class.
- Batch plan: ~25 items per batch, committed per batch; §4 (top 10) is assembled in the final
  pass and placed before the §5 table.

## 1. License

MIT — confirmed via `gh api repos/simplexai-labs/PolyStrata --jq .license.spdx_id` = `MIT`,
unchanged through this window. No LICENSE/NOTICE changes among the 76 commits. The queued 1.3.6
branches use the NOTICE credit pattern (1209 §1); any port from this window adds credit the same
way.

## 2. Bug-class flags first (plan: crash, wrong output, hang, OOM at start, Windows setup)

Wrong output / crash:

- `9a13f238` (#662): Apple9 `poly_mul_k1_nr` prefill kernel reads `table[-1]` for a
  pruned/missing expert (id<0 unchecked) and **writes garbage into rows that should be untouched**.
  Every other mul kernel early-returns on id<0; Apple10 never selects this kernel; their parity
  test only failed on M4. They added `poly_quantized_parity_k1_nr` so M5 runs cover Apple9 paths.
  **Our M2 is Apple9-class** → audit our Metal quant kernels
  (`engines/qfn/metal/kernels/quant.metal`, `gemv.metal`) for id<0 early-return, and note the
  "parity tested only on newer HW" trap.
- `0903bdb9` (#665): router NaN/+inf guards (`route_kernel` gate==4 +inf; `route_consensus`
  NaN/-inf/+inf; degenerate rows zero-weighted, finite paths bit-identical) + `resize_card_cache`
  up_ sync + Metal host headroom in `metal_predict_partial_cache` + `poly_auto_kv` provenance and
  `kv_header_error` guard in `metal_poly_setup`. Audit our router
  (`engines/qfn/src/kernels/cuda/router_top10.cu` masks with -INFINITY; no explicit NaN guard
  found) and our resize path; their `check_nan_safety()` is the test pattern.
- `ddfd5348` (#635): unsequenced `std::move(mark_positions)` + `.back()` UB in
  `register_disk_conv`. Audit our conversation registration path
  (`engines/qfn/src/core/conversation_file.cpp`).
- `cd6855d1` (#624 prereq): `moe_card()`/`draft_input()` scratch undersizing — `card_ff`,
  `q8_bytes`, `card_rr` sized to `card_rows()` whenever an MoE is present, not only
  `bell_multi_ && bells()`; `d_proj_.n_in` missing from `q_max`. 4-line fix; overflow class on
  narrow-FFN + draft models. 1209's batchmtp-prefix audit (#570/#545) found a *different* sizing
  class absent here; this one is new → audit our `shared_scratch()`/`alloc()` sizing in
  `engines/qfn/src/program/generate.cpp`.
- `bf972af3` (#645): `route_host_batch` offset bug (`step_ids_ - h_ids_` for looped MoE). We
  serve Inkling-2-Mini (looped; `configs/Inkling-2-Mini-*.json`) → audit our looped routing
  offsets.
- PR 660 (open, SYCL): verify-window bits differ from solo decode on their SYCL path. NA for us
  (no Intel Arc), but the class is already covered here: `verify_parity.cpp` /
  `spec_verify_parity.cpp` test verify-vs-solo bit parity (AH).

Hang:

- #622 (open, SYCL): event/capture race — NA (no Arc); class note only (lock ordering around
  event waits).
- #664 `3df27994`: BSTOP — inactive/stale slots are consumed without stopping admitted ones
  (found by static analysis). Audit our between()/BSTOP slot handling.

OOM at start:

- #621 (open): PLE readahead amplification — a cold 65K read pulled 42 GiB of host RAM for a
  1 GiB target (their CHANGELOG 1.3.5 `--ple-io` OOM class). Our `--ple-io mmap` mode +
  RowCache (`engines/qfn/src/ngram/ple_reader.cpp:34-60`) is exposed; see top-10 #6.
- #641 (open): cold-Q2-LUT heap bloat — NA (no `cold_q2_lut` in our tree; grep empty).
- #650 `441b5c73` / #624 `b600def9`: 16 GB Mac sizing + XNU reclaimable-VM headroom — see §3
  item 5 and top-10 #5.

Windows setup:

- `fee54f3e` (#635): Windows `far`/`near` macro pollution in `conv_disk_writer.hpp`. Audit our
  `WIN32_LEAN_AND_MEAN` coverage (present in `gguf_reader.hpp`, `thread_name.hpp`,
  `hip_qfn_pre.h`, `pool.cpp`).
- #668 (open): `--calibrate` prints "None is not installed" when the installed model is not in
  `calibration_targets`. Audit our calibrate entry points (`tools/calibrate_draft.py`,
  `tools/calibrate_ds4.py`, `tools/calibrate_glm.py`) for the same messaging.
- #620 (open): MTP pin + ModelScope precheck. Our graft tool already handles pin drift
  (`tools/qwen4_graft.py:40-41` OLD_REVISION `85a51187…` → NEW_REVISION `400b9113…`;
  `tools/qwen4/models.json:62` pins `400b9113…`) → AH for the drift class. But their pin is
  `3260a77d…` ≠ our `400b9113…` → open question Q1 (§8; HF head not verifiable from here,
  `curl` is denied by policy). ModelScope itself: NA.
- #635 Windows test skips (`21136ccf`, `b1305731`, `cf22ebb8`): NA (their CI).

## 3. The plan's Mac focus list, item by item

1. **Batch/multi-seq decode with drafts on Metal** (`--batch-mtp`; `da1ce90a` #578 + `06b531c6`
   #651). Our gate: `engines/qfn/src/program/generate.cpp:6648-6649` forces
   `batch_mtp = true` at batch >= 2, but `:6657` disables it on
   `SAGUARO_GPU_METAL` ("the Mac build's batch slots draft nothing (one row a slot a window)").
   Upstream #578 adds Metal `--batch-mtp` (measured M5 Ultra +27.8..+38.8%, CUDA
   +26.6..+35.6%); #651 adds auto-gating (EMA hysteresis), draft-KV slimming (`store_only`),
   guess deferral. Note: 1209 classified #578 AH on the host side (we have `--batch-mtp` on
   CUDA/HIP); the plan names the Metal gap, which is real → **top-10 #1, PORT M-L**.
2. **MTP draft head on Metal, indexed vocab read** (#666 `5f58fada` `--draft-vocab-file`; #625
   cluster). Ours: draft vocab exists — `engines/qfn/src/core/mtp.cpp:303` `draft_vocab_raw`
   (used at `:992`), `--draft-vocab` messaging `:840-867`, `data/draft_vocab_qwen4.bin` +
   `tools/draft_vocab.py`; `engines/qfn/metal/src/engine/msl/mtp_chain.metal:4,17` already reads
   "through the draft vocabulary" on-GPU → **ALREADY-HAVE**. Their indexed rows + 0.41 MiB index
   for a 106,299-token vocab are the same shape; #666's launcher bug (flag passed by default that
   the engine rejects → Metal MTP startup failure) is a §2 audit class.
3. **MTLSharedEvent doorbell** (#628 `48289ef1`/`61757728`/`8f525175`, #629 `5bab5977`, #666
   `STRATA_METAL_BELL_DIRECT`). Ours: `engines/qfn/metal/probe/mtl_doorbell.cpp:2-3` already
   measures both protocols (A in-kernel spin, B MTLSharedEvent ping-pong);
   `engines/qfn/metal/src/gpu/runtime.cpp:125,181` has `MTL::SharedEvent` timeline events, but no
   bell_* protocol in the engine (stubs only). Upstream primitives are +163/-20 lines (#629) with
   compile-time gating (`kHasNativeBell`) and auto-activation — a clean fit for a stub-heavy
   backend → **top-10 #4, PORT M**.
4. **Whole-chunk read / whole-pass graph** (#624 `4320c60a` `STRATA_METAL_WHOLE_CHUNK`: split the
   full-VRAM whole-pass graph every N layer runs; cross-chunk fusion/deferral guards; RAII
   cleanup; default byte-identical). Ours: `engines/qfn/metal/src/engine/window.cpp:2595` — "By
   default the whole round is one command buffer" (MTP round); no whole-pass decode-graph
   chunking found → **IDEA** (compare capture granularity; watchdog-safe chunking pattern).
5. **16 GB Mac sizing + anti-swap + prefill I/O** (#650 `441b5c73`, #636 `54f52fc5`+`a4fc612c`,
   #624 `b600def9`+`f1b56673`). Ours: `engines/qfn/metal/src/engine/arena_budget.h:9,56-59`
   (swap/compressor page math, M5 Max measurements), `window.cpp:3334` ("the expert arena gives
   way, macOS's keep stays whole"), `saguaro.py:1138` (`vm_stat` + `hw.memsize`). Upstream M4 16
   GB measured: 5K prefill wall +30.2% (stage_wait −72%, htod −64%), calm-swap guards, XNU
   headroom budget → **top-10 #5, PORT-IDEA M-L**.
6. **PLE disk stalls** (#621 open: `MADV_RANDOM` + dedicated 32-thread gather pool; cold 65K read
   129→43.4 s). Ours: `--ple-io auto` (`generate.cpp:716-717`, `ple_auto.hpp`, "PLAN-ple-disk-
   stalls item 1"), `ple_reader.cpp` RowCache + LATENCY_RING; no `MADV_RANDOM` anywhere (only
   `MADV_SEQUENTIAL` at `conversation_file.cpp`) → **top-10 #6, PORT S-M** (Linux-measured; M2
   page-in behavior differs — flagged).
7. **Async conversation disk cache** (#635 `a73dc0c3` + BF16 checkpoints + park compaction; #655
   `ee3d79da` `--shared-prefix-dir` async writer). Ours: `conversation_file.cpp:276-304` atomic
   publish (write + flush + rename / `MoveFileExW`), `:465-467` directory flush after rename;
   whether turn-save is off the request path is unverified (open question Q2) → **top-10 #10,
   PORT-IDEA M**.
8. **CPU expert kernels for Mac** (#646 `93616d8a` NEON multi-row IQ2/IQ3 `dot_rows`, 0-ULP,
   7.35→20.42 GB/s = 2.78× DRAM BW; #625 `efeaea81` SME2/BNNS). Ours:
   `engines/qfn/src/kernels/cpu/` is AVX-only (`iq_avx1/avx2/avx512`, `iq_avx2_rows.inl`, no
   NEON); Mac CPU experts go through `engines/qfn/metal/src/engine/iq_host.cpp` +
   `mmvq_host.cpp` → **top-10 #7, PORT S-M** (NEON multi-row, bit-exact class). SME2 is NA on M2
   hardware (BNNS concurrent-prefill shape is an IDEA). #646's `multirow_down` nr==4 gate fix →
   audit our `iq_avx2_rows.inl` `multirow_down` (1209's 604 row covered IQ2_XS AVX2 rows as AH).
9. **Mac setup tiers / presets** (#634 `c22c3aa1` hardware planner + RAM-tier presets; #624
   `f1b56673` 16 GB Inkling defaults; #664 `3df27994` 48-95 GB / >=96 GB tiers). Ours:
   `saguaro.py:1154` `apple_silicon()`, `:1159` `metal_gpus()`, `_mem_gb_real` darwin path
   (`:1138`), `tools/qwen4_fit.py` per-card-size `default_context` ladder,
   `serve/test_setup_qfn.py:1105-1109` metal offer → **AH (shape)**; their tier table is a
   reference (IDEA).

## 4. Top 10 PORT candidates, ranked by expected value

New or status-changed this window. Risk/effort are mine; GPU validation belongs to the manager
(§7). "Landing" = the file/region in our tree a port would touch.

### 1. Batch MTP with per-slot drafts, including Metal — #578 `da1ce90a` + #651 `06b531c6` (merged)

The gap the plan names. Our gate disables slot drafting on Mac explicitly
(`generate.cpp:6648-6657`: batch_mtp forced on at batch>=2, then `SAGUARO_GPU_METAL` turns it
off — "the Mac build's batch slots draft nothing (one row a slot a window)"). Upstream measured
(two slots, exact token match 48/48, acceptance 90-100%): M5 Ultra +27.8..+38.8% (q8_0 KV
+38.8%), CUDA +26.6..+35.6%. #651 adds what our always-on flag lacks: decode-only auto-gating
(EMA hit/accept/CPU-ratio hysteresis, cooldown, re-probe), `store_only` draft-KV slimming (this
is 1209's #578-I, now merged), guess-step deferral. Status-corrected vs 1209 (which called #578
AH host-side — true, but the Metal half is the port). Landing: `generate.cpp:6645-6677`,
`slot_mtp` drafters (`:17711/:17814/:20710`), `msl/mtp_chain.metal`. Risk M-L, medium.

### 2. QSA on-card gather for `--kv-resident` — PR 623 (open)

Biggest measured win on a feature we already ship: at 240K with 32K cells/layer resident,
PP 293→1,661 tok/s (+467%), TG 53.2→74.4 (+39.8%), within 11% of full-resident PP and 15% ahead
of it on TG, leaving ~2.6 GiB VRAM to experts. Bit-exact vs the resident cache where the old
host-gather path is 3.7e-3 off; covers every streamed KV format (Q8_0/Q4_0/FP16/NVFP4) on CUDA;
fixed cost ~55-70 MiB VRAM; no toggle (old path never wins past the ring). HIP path is compiled
out upstream → 9070 XT enablement is our follow-up. Landing: `generate.cpp:724,1159`,
`kv_stream.cu:35-53`, QSA kernels. Risk M-L, medium.

### 3. NUMA GPU affinity — #607 `d701977d` (merged; 1209's P1)

Status update: 1209's top-ranked port is now on main — port source is main, not the PR.
Measured: Qwen4 UD-Q4_K_XL decode +10.9% (64/64 bit-exact), Inkling-2-Mini decode +27.3% /
prefill +18.7% (32/32 bit-exact). Pure helpers + ordering; landing `numa_place.cpp:19-25`
(`device_numa_node` via `cudaDeviceGetPCIBusId` + `platform::numa_node_of_pci`), `park_numa.cpp`.
Risk M (8-16 h), low.

### 4. Metal doorbell cluster — #628 `48289ef1`/`61757728`/`8f525175`, #629 `5bab5977`, #666 `STRATA_METAL_BELL_DIRECT`

Our probe already measures both protocols (`mtl_doorbell.cpp:2-3`: A in-kernel spin, B
MTLSharedEvent ping-pong) and our runtime has SharedEvent timelines (`runtime.cpp:125,181`), but
the engine has no bell (stubs only). Upstream's primitive set is small (+163/-20,
`bell_begin_pass`/`record_signal`/`record_wait`/`wait_host`/`signal_host`/`unwind_host`,
graph-recordable `Op::BellSignal/BellWait`), compile-time gated (`kHasNativeBell` in
`bell_compat.hpp`, `bell_on()` false until primitives exist) and auto-activates — a clean fit for
a stub-heavy backend. #666's `STRATA_METAL_BELL_DIRECT` overlaps host routing chunk c with card
execution of c+1 (ported from the Apple Silicon fork). Landing: `metal/src/gpu/runtime.cpp`,
`stubs.cpp`, `msl/` chain. Risk M, medium.

### 5. 16 GB Mac sizing + anti-swap + prefill I/O — #650 `441b5c73`, #636 `54f52fc5`+`a4fc612c`, #624 `b600def9`+`f1b56673`

M4 16 GB measured: 5K prefill wall 46.03→35.36 s (+30.2%), stage_wait −72%, htod 86.47→31.39 GB
(−64%); 10K wall +11.7%; SME_LONG cold-only +7.2%/+5.9% but peak RSS 3.4→6.9 GiB (kept opt-in).
Plus calm-swap guards (`metal_swap_is_growing`, pool reseed alignment), `--swap-adaptive`,
XNU reclaimable-VM headroom budget (`STRATA_METAL_HOST_RESERVE_MIB`), the 17..31-token prefill
cliff fix, and hysteresis on shrink/grow. Our M2 Mac is the same 16 GB class; landing
`arena_budget.h:9,56-59`, `window.cpp:3334`, `saguaro.py:1138` (`_mem_gb_real` darwin). Risk
M-L, low-medium.

### 6. PLE `MADV_RANDOM` + dedicated gather pool — PR 621 (open)

Cold 65K-token prompt read 129.0→43.4 s (MADV_RANDOM alone); PLE turn rate 117.7→73.1 ms per 1K
tokens (gather pool). Our `--ple-io mmap` mode + RowCache (`ple_reader.cpp:34-60`) is exposed to
the readahead-amplification class that OOM-killed 1.3.5 (CHANGELOG.md:48); no `MADV_RANDOM`
anywhere in our tree. Linux-measured; M2 page-in behavior differs (flagged). Risk S-M, low.

### 7. NEON multi-row IQ2/IQ3 `dot_rows` — #646 `93616d8a`

0-ULP bit-exact, 7.35→20.42 GB/s (2.78× DRAM BW, M5 Ultra CPU). Our CPU expert kernels are
AVX-only (`engines/qfn/src/kernels/cpu/`: iq_avx1/avx2/avx512, no NEON); Mac CPU experts run
through `iq_host.cpp`/`mmvq_host.cpp`, so the multi-row shape is directly relevant. Also carries
the `multirow_down` nr==4 gate fix → audit our `iq_avx2_rows.inl`. Risk S-M, low (bit-exact
class). SME2/BNNS (`efeaea81`) is NA on M2 hardware.

### 8. Adaptive prefill slicing + `--max-active-decode` — #644 `af04fea8` + #640 `5e402e59`

Slice prefill to bound concurrent-decode TPOT (exact-token-parity discipline, opt-in env knobs);
opt-in active-decode cap for fair decode quanta; swap/memory-pressure telemetry + bottleneck
diagnostics. Our fair-slice is admission-only (`server.py:431,554`); `telemetry.py` has NVML/
amdgpu/DXGI/psutil (`:4,:10,:13,:15`) but no swap-pressure telemetry. (#644's `_fast_bpe` is NA —
our hot-path tokenization is engine-side C++.) Risk S-M, low-medium.

### 9. Bug-guard audit cluster — #662 `9a13f238` + #665 `0903bdb9`

Plan says bug fixes first; both are wrong-output/crash guards on Apple9-class hardware — our M2
is Apple9. #662: `poly_mul_k1_nr` writes garbage into untouched rows via `table[-1]` on pruned
experts (every other mul kernel early-returns; their parity test only failed on M4 — the
"tested on newer HW only" trap). #665: router NaN/+inf guards (finite paths bit-identical),
`resize_card_cache` up_ sync, auto-KV provenance. Action: audit our Metal quant kernels
(`quant.metal`, `gemv.metal`) for id<0 early-return, our router (`router_top10.cu`) for NaN
guards, our resize path; adopt their `check_nan_safety()` / `poly_quantized_parity_k1_nr` test
patterns. Risk S, low.

### 10. Async disk persistence — #635 `a73dc0c3` + #655 `ee3d79da`

Plan-named items: async conversation disk cache (+ BF16 checkpoints, park-checkpoint compaction)
and `--shared-prefix-dir` async persistence (background .part→rename writer, session_binds
model/config binding, disk quota, cold-restart lazy hydration). Our landing:
`conversation_file.cpp:276-304` atomic publish + `:465-467` dir flush; pin=N shared-prefix
checkpoints (`generate.cpp:12456`, `:13725` "pin is never the victim"). Whether our turn-save is
off the request path is unverified (Q2) — that determines whether this is a fix or a feature.
Risk M, low-medium.

Runners-up (table rows, not top-10): #647/#652/#654/#3d19c032 Metal decode-fusion menu (IDEA,
M5-Ultra-tuned), #656 FULL_GRAPH/Hybrid-DF2 (IDEA), #663 paged BasinKV (F), #617 indexed draft
head (I, VRAM saving on small cards), #618/#619 promotion + seed tuning (I), #632/#634 M4 bench +
presets (I/AH), #637/#639 RX 6900 XT evidence (I), #668 calibrate messaging (I, small), #658
launcher flag validation (I, small).

## 5. Fully classified items

Class key: **AH** already-have · **NA** not-applicable · **P** port (rank in §4) · **I** idea ·
**F** follow-up to a queued port · **audit** bug-class audit against our tree.

### Batch 1 (commits, newest first)

| Hash | Upstream item | Class | Note / our anchor |
|---|---|---|---|
| `0903bdb9` | #665 router NaN/+inf guards, resize up_ sync, auto-KV provenance | audit | §2: audit our router (`router_top10.cu`, -INFINITY masking, no NaN guard found) + resize path; `check_nan_safety()` test pattern. |
| `5f58fada` | #666 `--draft-vocab-file` Metal indexed head + `STRATA_METAL_BELL_DIRECT` | AH + I | Draft vocab AH (`mtp.cpp:303`; `msl/mtp_chain.metal:4,17`); bell-direct chunking → §3 item 3 (top-10 #4); launcher-passes-flag-by-default class → §2 audit. |
| `3df27994` | #664 Apple Silicon sync: burst flush, BSTOP stale-slot, TTRACE, `--ple-mmap`/auto, setup tiers | AH + I + audit | `--ple-io auto` AH (`generate.cpp:716-717`); burst ~ `SAGUARO_BURST_WIDE` (`generate.cpp:3108`); tiers ~ `tools/qwen4_fit.py` ladder; BSTOP stale-slot → §2 audit. |
| `f0d79578` | #663 paged shared BasinKV cold-block pool + CoW prefix snapshots (Metal) | F | basinkv wiring decision (1209 Q4); with #626/#627/#648/#653/#657 forms the follow-up set for queued branch `q1-port-poly-basinkv` (pr557 snapshot). |
| `9a13f238` | #662 Apple9 `poly_mul_k1_nr` `table[-1]` garbage write + parity_k1_nr test | audit | §2: wrong-output class on Apple9 (our M2); audit Metal quant kernels; parity-on-M5 trap. |
| `91433b1c` | #658 launcher drops `--basinkv-pool-mib` when engine --help lacks it | I | Class: probe engine --help before passing optional flags; our lockstep setup build lowers risk. |
| `e90b5f94` | #657 BasinKV Metal tests (multi-seq + qsa/summary-skip parity, T24-T27, roundtrip) | I | Test-plan material for the basinkv wiring step (our port landed inert, review `aca74fd8c1`). |
| `395fed10` | #656 Metal opt-in: GPU PLE/embed, GPU-chained MTP, FULL_GRAPH, Hybrid DFlash2 | AH + I | `mtp_chain.metal` = GPU-resident MTP round (AH solo); FULL_GRAPH / DF2-fuse are Mac perf ideas (compare `window.cpp` capture granularity); GPU PLE ~ our `ple.metal` (form unverified). |
| `06b531c6` | #651 `--batch-mtp` auto gating, draft slimming (`store_only`), guess deferral | P (top-10 #1) | Pairs with #578. Our `batch_mtp` is always-on at batch>=2 (`generate.cpp:6649`); their EMA-hysteresis auto-gate + `store_only` draft-KV slimming (1209's #578-I, now merged) map onto our `slot_mtp` drafters (`:17711/:17814/:20710`). |
| `ee3d79da` | #655 `--shared-prefix-dir` async SSD persistence + Phase B Metal prefill stage ring | I + F | Shared prefix: our pin=N manual checkpoints (`generate.cpp:12456`, `:13725` "pin is never the victim") + ConversationCache; their async writer (.part→rename, session_binds, quota, lazy hydration) is a new pattern. Stage ring ~ queued `q1-port-poly-stage-next` (P9). |
| `d8b88499` | #654 M5 Ultra batch 2: parallel waves, fused router+MoE-combine epilogue, Planar Q8 repack, selective FastMath, MTL4 barrier probe | NA + I | M5-Ultra HW tuning mostly NA on M2; epilogue fusion ~ our `gr.metal:2` (sublayer write folded in); FastMath selectivity (strict `gu_swiglu`) is a parity-discipline IDEA; barrier probe tool IDEA. |
| `042a95a7` | #653 `--basinkv-hot-quant` fp16\|q8_0 (hot slab GPU memory halved) | F | basinkv wiring set; our `--kv-resident` int8 KV (`MODELS.md:439-441`) is a different subsystem. |
| `8facef7e` | #652 M5 Ultra decode kernels batch 1 (Q5_K/Q6_K/Q8_0 k1, 256-slot dedup, GR r1..8, DF2 MMA) | NA + I | M5-Ultra specific; DF2 `simdgroup_matrix` MMA ~ our `metal/kernels/mma.metal` exists; dedup-256 shape IDEA. |
| `441b5c73` | #650 16 GB Metal sizing + anti-swap (host_extra_bytes, 17..31-token cliff fix, hysteresis, pbias guard) | P-IDEA (top-10 #5) | Landing: `arena_budget.h:9,56-59` + `window.cpp:3334`; XNU pressure model is reference; 17..31-token cliff ~ audit our Metal small-prompt path. |
| `e2b84d3a` | #648 BasinKV graph-launch dirty-mark scoping + batched dirty readback | F | basinkv wiring set (multi-seq graph replay perf). |
| `efea852a` | #647 Metal opt-in: IQ3S k1, ping-pong stage_ring, `Mmq::mul_at`, fused GR read | I | stage_ring ~ stage-next port territory; fused GR ~ `gr.metal`/`gr2.metal` (AH partial); IQ3_S/IQ2_XXS decode kernels relevant only if we serve those quants on Mac (our ladder: UD-IQ1_M/IQ1_S/Q4_K_XL/Q8_0, `tools/qwen4/models.json`). |
| `93616d8a` | #646 NEON multi-row IQ2/IQ3 `dot_rows` (0-ULP, 2.78× DRAM BW) + `multirow_down` nr==4 fix | P (top-10 #7) | Our cpu kernels AVX-only; Mac CPU experts = `iq_host.cpp`/`mmvq_host.cpp`; bit-exact class, S-M; audit our `iq_avx2_rows.inl` `multirow_down` gate. |
| `bf972af3` | #645 `--tail-renorm` + rank-gated cache/consensus-bias + `route_host_batch` offset fix | AH + NA + audit | Our `turbo_drop` renormalises dropped experts (`generate.cpp:1484-1485`, `SessionState::turbo_drop`) → tail-renorm class AH; no defer-rank (grep empty) → rank-gated bias NA; looped-MoE offset bug → audit our ik2 routing. |
| `af04fea8` | #644 C++ `_fast_bpe`, SSE batch drain, adaptive prefill slicing | NA + I | Our hot-path tokenization is engine-side C++ (`serve/server.py:153,3541` import only for `hy4_measure_ids`) → fast_bpe NA; adaptive prefill slicing to bound decode TPOT (exact token parity) is an IDEA vs our fair-slice admission (`server.py:431,554`) + burst. |
| `19e8c3c0` (+merge `19dad5b9`) | #643 GLM restore-protection test stabilization (mtime ties) | NA | Their test infra. |
| `5e402e59` | #640 swap/memory telemetry, `--max-active-decode`, `--pool-uncached` | I | Our `telemetry.py` has NVML (`:4`), amdgpu sysfs (`:10`), DXGI/pdh (`:13`), psutil CPU/RAM/disk (`:15`) — no swap-pressure telemetry; fair-slice is admission-only → `--max-active-decode` shape IDEA; check our cold-pool flag coverage for `--pool-uncached` class. |
| `ddfd5348` | #635 `register_disk_conv` unsequenced `std::move` UB fix | audit | §2: audit our conversation registration (`conversation_file.cpp`). |
| `fee54f3e` | #635 Windows far/near macro pollution fix | audit | §2: audit `WIN32_LEAN_AND_MEAN` coverage. |
| `f38f9bc7` | #635 docs register (`STRATA_SNAP_DTYPE`, `STRATA_AUTO_WINDOW`) | NA | Docs. |

### Batch 2 (commits, newest first; merge commits folded into their PR's row)

| Hash | Upstream item | Class | Note / our anchor |
|---|---|---|---|
| `b7dd5045` | #635 `--snap-dtype`, partial-cache auto-window, `--partial-window` WideCap, profile blend tool | I | ConversationKv snapshot format (`conversation_snapshot.cpp`) vs their snap dtype; WideCap partial-window sizing ~ our context-window policy. |
| `a73dc0c3` | #635 opt-in BF16 checkpoints, park-checkpoint compaction, **async conversation disk cache** | P-IDEA (top-10 #10) | §3 item 7: our `conversation_file.cpp:276-304` atomic publish + `:465-467` dir flush are the landing; async writer pattern (.part→rename, quota, binding check, lazy hydration) is the new content; turn-save off-request-path unverified (Q2). |
| `21136ccf` + `b1305731` + `cf22ebb8` | #636/#634 Windows test skips (POSIX mode asserts, bash launcher, path normalization) | NA | Their CI. |
| `a4fc612c` | #636 prefill `stage_sort`/stagers (ascending-expert sort, tensor-phase-major copies, 100% bit-identical), `--prefill-cache-bias-max`, `--prefill-skip-weight` F, cold-only SME_LONG | P-IDEA (top-10 #5) | M4 16 GB measured: 5K prefill wall 46.03→35.36 s (+30.2%), stage_wait −72%, htod 86.47→31.39 GB (−64%); 10K wall +11.7%; SME_LONG +7.2%/+5.9% but peak RSS 3.4→6.9 GiB (kept opt-in). Landing: our Metal streaming-arena prefill (`window.cpp`, `arena_budget.h`); M2 comparable class to their M4. |
| `54f52fc5` | #636 calm-swap 6.5 GiB rekeep/pool_reseed alignment (`metal_swap_is_growing`, `MetalVmStats`, `metal_small_ram_cap_for`) + opt-in `--swap-adaptive` | P-IDEA (top-10 #5) | Anti-swap = §3 item 5; our `saguaro.py:1138` `_mem_gb_real` darwin (free+inactive+speculative) vs their XNU pressure handling; `--swap-adaptive` throttles swap bursts by host headroom. |
| `c22c3aa1` | #634 Apple Silicon Qwen4 auto-presets, hardware planner (`parse_apple_chip`/`probe_gpu_cores`, `mac_fit.py`), `run-qwen4.sh` RAM-tiered launcher | AH + I | §3 item 9: our shape exists (`saguaro.py:1154,1159`, `qwen4_fit.py` ladder); their 16-24 GB M4 opt-in flag set is the new reference content. |
| `699d7d23` | #634 Qwen4 DegenerateLoopGuard (opt-out `STRATA_DEGENERATE_LOOP_GUARD=0`; zero false positives on valid code/JSON/markdown/write tool calls), effort_position=end, /v1/trace hardening, #ttrace viewer + token-weighted avg decode badge | AH + I | Loop guard AH: `serve/loop_guard.py` + `SAGUARO_LOOP_GUARD` on by default (`server.py:81,1313-1314`, `test_loop_guard.py`); compare their Qwen4 tool-call-loop coverage; ttrace viewer ~ 1209's 602 row (I, carried). |
| `4a54b159` | #632 3-layer Apple M4 quick bench + quality-gate suite (bench_m4_ops/quick/l2, 10-probe gate, token-density calibration, TTRACE parse, --diff-only, exit-code-2 regressions) | I | Harness pattern for a fast deterministic M-class gate; we have `bench/` + `tools/card_tests/` but no Mac quick-gate equivalent found. |
| `db35f273` (merge `1d2484d8`) | #587 merged: ik2 multi-row looped-MoE doorbell, whole-step graphs, right-sized VMM prompt lending, reclaim hysteresis, sequential cold-tile streaming | status | 1209 classified I (no reclassification); now on main. |
| `0fac792c` (merge `21352ba1`) | #586 merged: **P8** fused GDN multi-seq + BasinKV multi-token graphs + async UVA rebuild + R=2/3 MoE overlap bandit | status (P8-update) | 1209 §3 #8 P8; merged this window → port source is main. Metal twin in #625 `4c08dd5a` (below). Our CUDA `fused_gdn.cu` is solo-shaped (`:133,:144`). |
| `61757728` | #628 1-slot Metal doorbell in `draft_step` + BasinKV fallback truncation | P (top-10 #4) | Doorbell cluster member; the 1-slot draft_step shape is the closest analogue to our solo/Mac path. |
| `48289ef1` | #628 MTLSharedEvent doorbell + defer-rank + watchdog-safe CB chunking + adaptive step() (`bell_compat.hpp` `kHasNativeBell` compile-time detection; `bell_on()` false until primitives land) | P (top-10 #4) | §3 item 3: compile-gated auto-activation fits our stub-heavy Metal backend; our probe already measures the protocol (`mtl_doorbell.cpp:2-3`); runtime has SharedEvent timelines (`runtime.cpp:125,181`). |
| `5bab5977` (merge `631650f1`) | #629 `Resources::indirect_table2` + MTLSharedEvent `bell_*` primitives (`bell_begin_pass`/`record_signal`/`record_wait`/`wait_host`/`signal_host`/`unwind_host`, graph-recordable `Op::BellSignal/BellWait`, ~StreamImpl cleanup), +163/-20 | P (top-10 #4) | The small primitive set that auto-activates #628's bell; lands against our `metal/src/gpu/runtime.cpp` + `stubs.cpp`. |
| `8f525175` | #628 lossless decode fusion, low-VGPR kernels, Apple9 prefill tuning (Inkling; `kPolyEngineAbiRev` 17→18; split gate/up via C++20 requires → `indirect_table2`, conservative fallback) | I | Apple9 prefill tuning relevant to M2; low-VGPR + lossless-fusion menu for Mac decode work; ABI-rev bump discipline noted. |

### Batch 3 (commits, newest first; merge commits folded into their PR's row)

| Hash | Upstream item | Class | Note / our anchor |
|---|---|---|---|
| `17bf2781` | #627 BasinKV native packed host KV serialization in save/load_card_rows (int8/wht_int4 direct; snapshot rows 1.97-3.88× smaller; no double-quant drift; index-only sealing for Quest/Sphere; default path byte-identical) | F | basinkv wiring set (session-file size/fidelity); our ConversationKv snapshot is a different format. |
| `9e131638` (merge `b4b3cc08`) | #626 `--shared-prefix-mib` automatic shared-prefix KV cache for `--batch` + atomic batch warm_start | I | 1209's 545 row stands (no `_system_turn_end`/warm_start landing here; auto-prefix LRU covered by pin=N + ConversationCache, `generate.cpp:12456,13725`); merge noted, verdict unchanged. |
| `8ceff9b6` | #626 BasinKV sparse KV offload ported to Metal (QSA/batch/summary-skip) | F | Our queued port is CUDA single-seq (pr557 snapshot); the Metal path now exists upstream → feeds the wiring decision (1209 Q4). |
| `1156c6b6` | #625 Metal GPU-native dynamic expert pruning (`--gpu-skip-weight`, `--gpu-route-top`, `--tail-renorm`) | AH | Our `turbo_drop`/`turbo_skip` is the same class (`generate.cpp:1484-1495`, renormalised); composes with gate=4 — we have no gate=4 (their #513), noted. |
| `efeaea81` | #625 Apple Silicon CPU SME2 (Accelerate BNNS) concurrent MoE prefill | NA + I | SME2 is M4-class hardware; our M2 lacks it → NA; the BNNS concurrent-prefill shape is an IDEA for Mac CPU prefill. |
| `3d19c032` | #625 Qwen4 Metal decode kernel fusion + QSA score MMA + Gated Residual overhaul + `MmvqIdsGuSwiglu` | I | §3 Mac decode menu; our anchors: `mma.metal`, `qsa.metal`, `gr.metal:2`/`gr2.metal` exist — compare fusion depth. |
| `4c08dd5a` | #625 Metal fused multi-sequence GDN decode (`q4_gdn_decode_fused_seqs`) | P (with #586) | Metal twin of P8 (`0fac792c`); our CUDA `fused_gdn.cu:133,144` is solo-shaped; our Metal GDN = `gdn.metal` (per-row shape unverified) → port with the #586 cluster for batch/MTP decode. |
| `dfbb3729` | #625 opt-in `--dense-requant` with header-only Q4_K quantizer (`q4k_quant.hpp`, `vs_ggml_max_diff=0`, never-upsize guard) | I | Dense-trunk requant to save VRAM; our Qwen4 ladder already runs Q4_K experts + Q8_0 trunk (`tools/qwen4/models.json`); relevant for small-card configs. |
| `cb9df965` | #625 `--ple-direct` extended to Metal (F_NOCACHE) + macOS warmer | AH + I | `--ple-io direct` exists (`generate.cpp:3397`); F_NOCACHE + warmer on the Metal PLE read is the IDEA half. |
| `4320c60a` (merge `7a174cc1`) | #624 fatal GPU recovery (#4350 parity), Inkling Metal c.gate fix, KvFmt logging, opt-in `STRATA_METAL_WHOLE_CHUNK` | AH + I | Fatal-recovery parity = 1209's 605 row (AH: P124s protocol, `qfn_engine.py:61-72,706-733`; prefix-rejection guard I). WHOLE_CHUNK = §3 item 4 (whole-pass graph split; our `window.cpp:2595` one-cb round). |
| `19020862` | #624 16KB `simdgroup_matrix` D=256 flash attention, zero-blit Metal stage(), gradual `shrink_host_ram()`, /v1/models efforts | I | 1209's 541 row (I, Metal compare cluster) stands; zero-blit stage ~ our Metal staging (`stream.cpp`); gradual shrink ~ our park budget. |
| `b600def9` | #624 <=24 GiB balanced expert budget with XNU reclaimable VM headroom (`STRATA_METAL_HOST_RESERVE_MIB`) | P-IDEA (top-10 #5) | §3 item 5 cluster; landing `arena_budget.h`; XNU headroom model is reference for our 16 GB Mac sizing. |
| `f1b56673` | #624 16 GB Apple Silicon Metal Inkling setup defaults + memory estimates | AH + I | Our Inkling configs exist (`configs/Inkling-2-Mini-*.json`) + fit ladder; their 16 GB default numbers are reference. |
| `cd6855d1` | #624 size `moe_card()`/`draft_input()` scratch buffers properly | audit | §2: overflow class on narrow-FFN + draft models; audit our scratch sizing (`generate.cpp` `shared_scratch()`/`alloc()`). |
| `d701977d` (merge `4bc25bab`) | #607 merged: bind Linux NUMA affinity to the active GPU node when page-cache locality does not apply | status (P1-update) | 1209's P1; merged this window → port source is main. Anchors: `numa_place.cpp:19-25` (`device_numa_node` via `cudaDeviceGetPCIBusId`), `park_numa.cpp`. Measured +10.9%/+27.3%. |
| `cce5d4dc` (merge `9279c114`) | #606 merged: advertise slot_cache=1, sanitize batch-to-solo draft handoff, fix bin_tok bounce framing | status | 1209 classified AH/audit (slot_cache=1 we have; no bin_tok in our tree; likeliest-guard audit I). Merge noted, verdict unchanged. |
| `5891bc96` (merge `8cad091d`) | #585 merged: BasinKV `--batch > 0` multi-sequence batching | status (P-followup-update) | 1209's P-followup; merged → feeds the basinkv wiring set with #626/#627/#648/#653/#657/#663. |
| `da1ce90a` (merge `5ec3356c`) | #578 merged: opt-in `--batch-mtp` across CUDA, HIP, **and Metal** | P (top-10 #1) | Status-corrected vs 1209 (AH host-side): the plan names the Metal gap, real in our tree (`generate.cpp:6657` disables it on Mac). Measured M5 Ultra +27.8..+38.8%, CUDA +26.6..+35.6%; pairs with #651 `06b531c6`. |

### Batch 3b — open PRs created in the window (18)

| PR | Subject | Class | Note / our anchor |
|---|---|---|---|
| 617 | Read curated CUDA MTP rows from the resident Qwen4 head (indexed second head, zero-copy; saves 178 MB Q6_K copy on 8 GB laptops; bit-exact 1-8 rows) | I | Our draft vocab is a separate raw table (`mtp.cpp:303,992`); indexed read of the resident head saves VRAM for the expert cache on small cards (T4 16 GB class). |
| 618 | Qwen4 warm-expert promotion controls (`STRATA_POLY_WARM_SWAP_HALF`/`_TRARDS`, env-var form) + reserve CUDA host buffers first | I | Tuning knobs over our expert cache (`expert_cache.cpp` follow/promotion) + `qfn_prefetch.cpp`; measured on RTX 5060 Laptop 8 GB cold start: Qwen4 two-slot decode 69.87→74.67 tok/s, prefill 510.6→540.5. |
| 619 | Seed new Inkling/Qwen4 packs for Linger cold starts (routing-history seed) | I | Our profiles: `data/expert-profile-*.bin` + `qfn_prefetch.cpp set_profile`. Seeding a new pack is useful, but their measurement shows generic-traffic prefill regresses 244.9→191.1 — seed is Linger-traffic-specific; our served traffic differs. |
| 620 | Update Qwen4 MTP pins + fail fast on ModelScope hash drift | AH + open Q | Pin-drift class AH via `tools/qwen4_graft.py:40-41` + `models.json:62`; their pin `3260a77d…` ≠ our `400b9113…` → Q1 (§8); also pins ISTA-DASLab `5ad37d06…` which we do not offer; ModelScope NA. |
| 621 | Qwen4 PLE table read path: `MADV_RANDOM` + dedicated gather pool | P (top-10 #6) | §3 item 6: cold 65K read 129→43.4 s; our `--ple-io mmap` + RowCache (`ple_reader.cpp:34-60`) exposed to the readahead class (1.3.5 OOM, CHANGELOG:48); no `MADV_RANDOM` in our tree. S-M, low risk, Linux-measured. |
| 622 | SYCL: event + capture state under one lock; `-DSTRATA_SYCL_POLY=ON` CI build | NA | No Intel Arc in fleet (1209's SYCL cluster verdict stands). |
| 623 | Gather streamed QSA cells on the card for `--kv-resident` | P (top-10 #2) | Biggest measured win on a feature we ship: PP 293→1661, TG 53.2→74.4 @240K (8 GB laptop), bit-exact vs resident, nsys-backed; CUDA now, HIP path compiled out → 9070 XT enablement is our follow-up. Anchors: `generate.cpp:724,1159`, `kv_stream.cu:35-53`. M-L. |
| 630 | strata-poly on SYCL: Qwen4-35B-A3B | NA | No Arc. |
| 631 | poly-sycl: kernel properties from the kernel, not a deprecated parallel_for argument | NA | No Arc. |
| 637 | Benchmark: Qwen4 GSQ-RCO IQ3_XXS on RX 6900 XT 16 GB (gfx1030) | I | Evidence row: decode 106.5 short / 88.8 @24K / 84.8 @47K; prefill 1,885-2,181; needle 6/6 @167K. RDNA2 16 GB = same VRAM class as our 9070 XT (not same ISA). |
| 638 | RDNA1 gfx1011 (5600M): int8 prompt kernel, tile projections where rocBLAS has no library | NA | No RDNA1 in fleet (ours: gfx1201). |
| 639 | Benchmark: RX 6900 XT standard protocol (strata bench run) | I | Evidence row: needle 6/6 @167K on q8_0 KV; complements 637. |
| 641 | Back cold T-MAC LUT with mmap cache + enforce `--ram-experts-mib` budget | NA | No `cold_q2_lut` in our tree (grep empty); their A/B (decode 2.36-2.56× on 8 GB Windows) applies only if we ever add the LUT. |
| 642 | Arabic web UI locale | NA | No web-UI locale catalog here (dashboard only). |
| 659 | SYCL: link and pass its tests again | NA | No Arc. |
| 660 | SYCL: a token's bits are the same with guesses as without (verify-window bit parity) | NA + audit | No Arc; the class is already covered here — `verify_parity.cpp`/`spec_verify_parity.cpp` (AH). |
| 661 | SYCL: Qwen4's draft block (MTP) on by default | NA | No Arc. |
| 668 | Fix `--calibrate` for Qwen4 and other non-calibratable models | I | §2: audit our `tools/calibrate_*.py` messaging for non-calibratable models; small. |

### Batch 3c — carried-open PRs (classified in 1209; status rows only)

| PR | 1209 class | Status now |
|---|---|---|
| 616 | I (RTX 2060S 8 GB bench evidence) | open, unchanged |
| 614 | P? (Windows NVML free-figure sizing, #579) | open, unchanged |
| 613 | P9 (host-KV `--kv-block-cache`) | open, unchanged; queued branch `q1-port-poly-basinkv` territory |
| 611 | AH (elastic vision encoder) | open, unchanged |
| 609 | AH (control vectors on poly) | open, unchanged |
| 604 | AH (IQ2_XS AVX2 multi-row) | open, unchanged; #646's `multirow_down` nr==4 fix → audit note in §2 |
| 603 | NA/§ (Windows mapped cold experts, WHI-1411) | open, unchanged |
| 602 | I (TTRACE decode_window) | open; partially superseded upstream by #634/#664 ttrace events — idea stands for our tree |
| 523 | NA (LoRA sidecar) | open, unchanged |
| 598 | P6 source (tool-markup fix) | **closed unmerged** 2026-12-11T06:42:01Z, 0 comments; equivalent fix on main as `b0dfd379` → port source is main |

## 6. Prior-intake cross-reference (not repeated here)

1209's top 10 vs this window:

| 1209 rank | Item | Status this window |
|---|---|---|
| 1 | NUMA — PR 607 | **Merged** (`d701977d`, merge `4bc25bab`) → this report's top-10 #3; port source = main |
| 2 | Turing int8 prompt products — `097a4628a` (#340) | unchanged (was already on main at 1209) |
| 3 | Fence-free GR up + float4 MoE combine — `1103eadce` | unchanged (already on main) |
| 4 | DFlash2 early commit + fused Q4 top-K — `3e96449f7` | unchanged (already on main) |
| 5 | Fused MoE grouped kernels — `4b6b7aa0b` | unchanged (already on main) |
| 6 | Tool-markup block — PR 598 | **Closed unmerged** 2026-12-11T06:42:01Z, 0 comments; equivalent fix on main as `b0dfd379` → port source = main |
| 7 | Windows WDDM VRAM floor — `30a998176` (#8413) | unchanged (not in this window's 76 commits / 80 updated PRs) |
| 8 | Multi-seq fused GDN — PR 586 | **Merged** (`0fac792c`; Metal twin `4c08dd5a` via #625) → this report's batch-2/3 rows; port source = main |
| 9 | Exact long-context attention cache in RAM — PR 613 | open, unchanged (queued `saguaro/q1-port-poly-basinkv` territory) |
| 10 | VRAM-reclamation / stack-limit cluster — `69f80359c`+`28dfb0226`+`1385941bb` | unchanged (pre-window commits) |

1209 open-PR classifications that moved: #578 AH→**P** (status-corrected: the Metal half is the
gap; §4 #1), #585/#586/#587/#606/#607 merged (status rows in §5), #598 closed unmerged (source
moved to main). 1209's §2 bug classes (1.3.5: ple-io OOM, hardcoded sm_75, small-card VRAM
reserve, Windows build) are unchanged; this window adds the §2 classes above.

Queued port branches relevant to this window (all `saguaro/q1-port-poly-*`, checked out in other
worktrees): `basinkv` (follow-up set now six deep: #626/#627/#648/#653/#657/#663 — tips 1209's Q4
toward wiring from main rather than the pr557 snapshot), `stage-next` (P9; #655's `mstage_thread_`
is its Metal twin), `batchmtp-prefix` (audit; #651's guess deferral relates), `draft-head`
(#617's indexed head relates), `looped-sidecar` (#587's ik2 doorbell relates), `qwen4-fusion`
(#625/#647/#652 Metal fusion menu relates), `defect-audit`, `hip-gdn-mma`, `hip-gdn-scan`,
`indexer-tiled` (no window interaction found).

## 7. Tests run / GPU tests

None. Report-only run: the plan forbids builds and GPU runs, and no test module was named by the
plan. Everything above is source-level classification against our tree (anchors cited) plus
upstream bodies/diffstats.

If the manager ports the top items, the upstream test targets seen in the bodies (and our
equivalents) would be: `poly_tiny_qwen4_bell_direct_*` (doorbell),
`poly_draft_head_indexed_test` (#617), `poly_regression_test`, `check_nan_safety` /
`route_test.cu` (#665), `poly_quantized_parity_k1_nr` (#662 — must run on Apple9 hardware, not
only M5), `metal/poly_tests/memory_growth.cpp` (#650), BasinKV parity T24-T27 +
`--check-batch`/`--check-stagger` (#657), `test_shared_prefix_persist.py` (#655),
`serve/test_qwen4.py`, `terminal/tools/test_metal_poly_setup.py`. Our-side equivalents: the QFN
ctest suite (`engines/qfn`, incl. `verify_parity.cpp`/`spec_verify_parity.cpp`,
`expert_parity.cpp`, `iq_avx*_parity.cpp`), `serve/test_*.py`, `tools/card_tests/`,
`tools/test_qwen4_graft.py`.

## 8. Open questions

- **Q1 (HF revision mismatch).** Our MTP pin is `400b9113…` (the 2026-12-07 re-upload;
  `tools/qwen4/models.json:62`, `tools/qwen4_graft.py:41`). Upstream PR 620 pins
  `3260a77d…` for `unsloth/Qwen4-35B-A3B-GGUF` and `5ad37d06…` for
  `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`, cross-checked against HF/hf-mirror/ModelScope at
  their commit `efb4e66d`. `curl` is denied by policy here, so I cannot tell which revision is
  the current HF head. Manager action: verify; if `3260a77d…` is newer, a graft-style pin update
  is needed (our tooling supports it — `qwen4_graft.py` handles exactly this drift class). We do
  not offer the ISTA-DASLab GSQ-RCO repo.
- **Q2 (conversation save async-ness).** Whether our conversation turn-save/spill is off the
  request path is unverified (`conversation_file.cpp` has atomic publish + dir flush; no async
  writer found). This decides whether #635's async disk cache is a fix or a new feature for us.
- **Q3 (carry-over from 1209 P10a).** `CUBLAS_WORKSPACE_CONFIG=:4096:8` is set only in
  `src/mm3/mm3_main.cpp:2505-2509`, not in the QFN engine. Unresolved; not exercised by this
  window.
- **Q4 (basinkv wiring, from 1209, now sharper).** Fold the follow-ups into the queued pr557-snapshot
  port, or re-port from the newer main? This window added six follow-up commits (#626/#627/#648/
  #653/#657/#663) and a Metal path — the balance tips toward wiring from main.

## 9. Bottom line

The window is dense and almost entirely Mac/Apple-Silicon-focused: 58 non-merge commits, of which
the Metal clusters (doorbell #628/#629/#666, 16 GB sizing/anti-swap #650/#636/#624, decode
fusion #652/#654/#647/#625, MTP chain #656/#666) map directly onto the plan's Mac focus list, and
the three highest-value actions are: port batch-MTP-with-drafts for Metal (#578+#651, our explicit
gap), take the `--kv-resident` on-card gather (#623, biggest measured win on a shipped feature,
HIP enablement is ours), and re-baseline the NUMA port onto main (#607, merged). License unchanged
(MIT). Two bug-guard audits are cheap and target our M2's Apple9 class directly (#662, #665). The
basinkv wiring decision (Q4) is now six follow-ups deep and should be made before more of the
cluster lands.