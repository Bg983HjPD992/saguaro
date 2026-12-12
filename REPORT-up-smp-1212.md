# REPORT-up-smp-1212 - the upstream intake survey: Strata, Project Maya, PolyStrata, from 2026-12-11 17:00 PST

Run of 2026-12-12 on branch `saguaro/q1-up-smp-1212` at `5e3df4a14f` (Saguaro 1.3.6). Report-only per
`PLAN-up-smp-1212.md`: no code changed, nothing built, no GPU touched, no sub-agents. Every file:line below was
opened in this session. Working data under `scratch/upstream-1212/` (gitignored): `strata_prs_full.json` (the 28
Strata PRs with bodies), `maya_prs.json` (4), `poly_prs.json` (6), the prior reports
`prev-{strata,maya,poly}-12{07,09,11}.md`, and a `--filter=blob:none` partial clone of PolyStrata under
`polystrata/`.

## 0. Scope, inputs, method, deviations

**Window.** The plan's literal window opens 2026-12-11 17:00 PST = 2026-12-12T01:00:00Z. The GitHub queries used
`updated:>=2026-12-12T00:00:00Z` (00:00Z = 16:00 PST), a one-hour-earlier superset so nothing at the boundary is
missed. Boundary notes: #4222 and #3800 were updated 01:45:30/31Z - in-window, but created 2026-10-23/10-26, i.e.
old PRs with in-window activity (comments/rebases), not new code; #9452 was created AND updated 05:46:30Z, after
the manager's input files would have been generated.

**Input reconstruction (deviation, disclosed).** The plan's input files `plans/q1/upstream-1212/*.{prs,commits}.txt`
are absent from this worktree and from all 2236 refs in the object store, and the plan's local clones
(`/data/llm/ref/strata-upstream`, `/data/llm/ref/polystrata`, `/data/llm/maya`) are outside this worktree, which
the run rules forbid reading. The lists were therefore reconstructed with `gh` (authenticated) plus `git fetch`
from GitHub - the same deviation the 12-11, 12-09 and 12-07 intakes documented. Counts found vs the plan's:
Strata **28** open PRs updated in-window (plan: 27 - the 28th is #9452, created 05:46:30Z), Maya **4** (all states,
matches), PolyStrata **6** open (matches).

**Mains.** Strata `7db50583b` unchanged (tip since 12-09 11:26 PST - the 12-11 survey's tip). PolyStrata
`0903bdb96` unchanged (the 12-11 survey's tip). Project Maya's `origin/main` HAS moved since the 12-11 survey's
fetch: `c3aeeefda9` -> `b770796804` (v1.2.13), five commits dated 12-11 10:53-15:13 PST - all before the literal
window opens (17:00 PST), so the plan's "no new commits on main" holds for the window, but the five are new to
every past survey and get a gap triage in section 3.2.

**Method.** Per the 12-11 section 0.4 rule, per-PR diffs were NOT fetched: classification is from title + body +
verification against this tree; any future port re-reads the branch. The do-not-repeat lists were checked: Strata
9342/9285/9283/9282/9295/9333/9353/9323/9204/9372, basalt `071a77177`/`0fe2b02ae`, Maya 1672 - none of the 38
items. Port branches verified in this session: Maya #941+#1687 merged into the tree via `a9a359a738` ("Merge
saguaro/q1-port-maya-941-metal into saguaro/q1-int-136 (passed review, 1.3.6)"); Maya #1590 ported at `d2e72e25aa`
(`SAGUARO_DS4_GRAPHS`); the gfx12-defaults branch carries Linux gfx12 only (not the Windows prefill cap); the
t75-fused-prompt and turing-qsa-gdn branches are separate work; `serve/loop_guard.py` is in the tree (the
loop-guard-repeats port).

**Fleet weighting (the plan).** T4 sm_75, P40 sm_61, RX 9070 XT gfx1201 (HIP), Mac Metal M2; AMD is held to the
CUDA exactness bar. Host CPUs AVX-only, no AVX2/AVX-512 (the 12-09 precedent). No sm_80+ card, no Intel Arc, no
NVLink/P2P on T4/P40; 2x/4x T4 boxes exist. Structural fact from the 12-11 survey: Strata's Qwen4 engine
(`engine/src/q4lite/`) is NOT our `engines/qfn` - a port is a reimplementation of the idea, not a cherry-pick.

## 1. FOR-1.3.7 - crash / wrong-output / hang / OOM-at-start class

This window carries no crash, wrong-output or hang fix for an engine we ship. One capacity-class item, whose
failure mode is VRAM waste at start that could become a start-fit failure on a large card:

**Strata #9449 - `generate`: cap `--expert-cache auto` at `n_layers * n_experts` when no profile is loaded.
PORT-S, MIT credit in NOTICE at port.** Their bug: with `--expert-cache auto` and no `--expert-profile` (NVFP4
packs, any new model), the auto sizing is capped only when a profile loads, so the cache is sized for
`n_layers * n_experts` phantom slots; on their 5090 the cache fell 23.67 -> 16.88 GiB (+6.8 GiB free) and prefill
gained +16.7-26.8% from the headroom. **Our tree has the same shape**: `engines/qfn/src/program/generate.cpp:8395`
reads `if (!profile.empty()) slots = std::min<int64_t>(slots, (int64_t) profile.size());` - the no-profile path
(the native-pack non-per-layer branches) is uncapped at `n_layers * n_experts`. The per-layer path already caps
(`generate.cpp:8533` and `:8673`, `if (q > g.n_expert) q = g.n_expert;`), Metal auto has its own cap
(`generate.cpp:8401`, `kMetalAutoCacheSlots = 1500`), and the explicit-size warning treats the profile as the cap
(`generate.cpp:8566-8572`, the #831 shape). **Fix**: one unconditional
`slots = std::min<int64_t>(slots, (int64_t) n_layers * n_experts)` at `:8395`, plus a CPU unit test on the sizing
arithmetic. **Fleet note**: today's cards do not trigger the condition - T4/P40/9070XT/Mac all size under 10,240
slots - so this is a defensive one-liner for large-VRAM cards or small quants, not a live bug here (open question
3). **Exactness**: none - slots are a cache-capacity knob, no token changes. **Risk**: low.

No other item in this window is crash/wrong-output class. The two CHECK-class audits that could produce one are
listed in section 3 (PolyStrata #660's verify-window bit stability; #9445's audit was completed by reading and
comes out NOT-APPLICABLE - see 3.1).

## 2. FOR-1.3.8 - speed items

Five, in the order the manager would likely take them:

### 2.1 Strata #9436 - Windows RDNA4: bare `--prefill auto` takes the gfx12 chunk ceiling. PORT-S/M, MIT credit.

Our Windows bare-auto prefill cap is 6144-token chunks (`engines/qfn/include/strata/platform/host_limits.hpp:19`,
`kWinHipAutoChunkCap = 6144`, origin #1630's commit-charge crash on a 7900 XTX) while the Linux gfx12 rule is
16384 (`generate.cpp:3924`, `o.prefill_auto_max = 16384;`, the 0.1.44 rule at `:3915-3926`). Their fix: Windows
discrete gfx12 takes the Linux ceiling; measured on a 9070 XT Windows box - 8K prompt 2515 -> 3310 tok/s, 31K
2749 -> 3761 (+31%/+37%), peak commit 64.0 -> 64.4 GB (unchanged in substance). **Port**: discrete gfx1200/1201 on
Windows takes 16384 - OUR Linux value, not their 32768 - keeping 6144 for gfx1100/7900 XTX; an escape hatch
mirroring their `STRATA_GFX12_CHUNK` (0 -> 6144). **Gate**: a Windows + gfx1201 host must exist - not on the
plan's hardware list (open question 4). **Risk**: low-medium (Windows commit charge is the origin of the 6144).

### 2.2 Strata #9404 - qwen4: run-config keys for the MTP drafter's `--mtp-q4` and `--spec-min-p`. PORT-S, MIT credit.

The engine flags already exist here: `--mtp-q4 all|proj|head` (`generate.cpp:1075-1076`, the `mtp_q4` field;
also `:1338`), `--mtp-draft-vocab FILE` (`:1077-1078`), `--spec-min-p` (`:975`, default 0.0). What is missing is
the run-config surface: `QFN_KEYS` (`serve/models.py:109-110`) carries no `mtp_q4`/`spec_min_p` key. Their
measurements: `--mtp-q4 head` decode +5.5% (sm_86 dual 3060/3080Ti, IQ4_XS trunk, layer-split 18); min-p 0.5
confirmed (0.3 and 0.7 cost -8%/-7%). **Port**: expose the two keys with their fall-back validation. **But**: A/B
on T4 first - their numbers are sm_86, our Q8G path already changes the Q8_0 mix on Turing, and their hardcoded
0.5 must NOT be imported as our default (ours is 0.0 at `:975`; open question 5).

### 2.3 PolyStrata #674 - serve: add opt-in reasoning_loop_recovery "wrap" mode. IDEA-M, MIT credit.

Their addition: a hesitation detector for NON-exact short-line loops ("Wait." / "Let me check." - low n-gram
coverage, so the exact-periodicity guard misses them) that closes `</think>` early instead of burning the full
budget; hesitations ran 8K-16K+ tokens on the small quants we ship. **What we already have**: the loop guard
(`serve/loop_guard.py`, default on) with `LoopDetector` (`:98`) checking exact periodicity, P_MIN 8 (`:51`) to
P_MAX 2048 (`:52`), penalty -> close-thinking -> stop; and the wrap-up machinery - `SAGUARO_BATCH_WRAP_SPILL`
(`serve/qfn_engine.py:281-283`), the thinking-budget wrap-up (`:1179`), the wrap-spill collect (`:2623`).
**Port**: extend `LoopDetector` with their short-prose-line score (their heuristic: last 16 non-empty lines, 15+
short - <=56 chars, <=9 words - code/JSON/lists skipped, threshold 0.65, checked every 128 tokens) and fire the
EXISTING close/wrap path. Note: ours is default-on where theirs is opt-in, so the new detector gets its own
off-switch. FOR-1.3.8.

### 2.4 Strata #9433 - Windows X3D: keep the default CPU expert pool on the V-Cache CCD. IDEA-M, MIT credit.

Their fix: on dual-CCD X3D Windows, pin the default CPU pool to the V-Cache CCD (`pick_pool_l3_domain`, portable,
unit-tested, `GetLogicalProcessorInformationEx(RelationCache)`); measured on a 9950X3D + RX 9070 XT - decode
window 17.9-19.5 -> 12.9-13.2 ms, CPU expert time 4.9-6.9 -> 1.0-1.2 ms, decode 95-118 -> 134-147 tok/s.
**Our state**: `engines/qfn/src/kernels/cpu/pool_affinity_win.hpp` has group/thread affinity only - zero
L3/RelationCache hits (verified); `pool_plan.hpp` is the portable home their function would slot into. **Gate**:
an X3D Windows host (open question 4).

### 2.5 Strata #9420 - opt-in `STRATA_EP2=1`: two-card tensor + expert parallel decode. IDEA-L, WATCH - no port now.

Their draft: dense TP by heads/rows, 256 experts split hottest-first, adaptive hot-tier swap, two all-reduces per
layer over a host mailbox + flag spin, per-card verify graphs; measured on 2x GTX 1080 Ti, 68-76 -> 70-84 tok/s
with `--spec 2` - modest, and the draft is early. **Our state**: `SAGUARO_PEER_HOT` (`generate.cpp:5707-5720`,
default 0.45 - both cards compute routed experts) is already an expert-parallel lite; layer-split + peer-device is
refused (`serve/qfn_engine.py:3938-3942`, the #665 rule). T4 has no P2P, so their host-mailbox transport
(`STRATA_EP2_HOST_MBOX`) is the only relevant path, and 2x T4 boxes exist. Revisit if the draft matures; their
engine is q4lite, so a port is a reimplementation. No action this window.

## 3. The rest, classified

### 3.1 Strata - 28 open PRs updated in-window

| PR | Verdict | Reason (this tree) |
|----|---------|--------------------|
| 9452 | ALREADY-HAVE | pick_slot re-check avoidance: our `_held_prefix`/`_held_of`/`_edited_prefix` (`serve/qfn_engine.py:2871-2904`) are already the post-fix shape - the held prefix is computed once per slot and the edited-chat branch reuses it; their 128K measurement (53.86 -> 8.07 ms) confirms the class, no re-check pattern here to fix. |
| 9451 | NOT-APPLICABLE | TUI house skip. |
| 9449 | FOR-1.3.7, PORT-S | section 1. |
| 9445 | NOT-APPLICABLE (audit done) | fixes their `STRATA_VHEAD_BITPLANE=1` stale-head-state bug (#9151); no VHEAD_BITPLANE switch exists in this tree (zero hits), and our capture registry is ALREADY keyed per window - `GraphRegistry::record(LayerType, int n_tokens, ...)` (`engines/qfn/include/strata/core/graph.hpp:96-101`) - so the single-shared-flag bug class cannot arise here. If per-window head state is ever adopted, keep the registry keyed per window. |
| 9444 | NOT-APPLICABLE | their Windows test fixtures (sparse truncate of model-sized files, 58 GB of TEMP); our tests do not fake model-sized files on Windows and the Windows test lane is theirs. |
| 9443 | NOT-APPLICABLE | `cp.async` double-buffered Q6_K decode head, sm_80+; no sm_80+ card in the fleet (T4 sm_75, P40 sm_61); precedent #9293. |
| 9439 | NOT-APPLICABLE | GUI house skip. |
| 9438 | NOT-APPLICABLE | their conversation SSD tier counters in /metrics; we have no SSD tier feature, and our /metrics already reports the session disk facts - files/bytes/max_bytes (`serve/qfn_engine.py:1351-1353`). |
| 9436 | FOR-1.3.8, PORT-S/M | section 2.1. |
| 9434 | ALREADY-HAVE | `SAGUARO_SM75_Q8G` - Q8_0 at 2-8 columns on Turing, default-on (`engines/qfn/src/kernels/cuda/native_mmvq.cu:2980-2988`, rows default 2, min-out 2048), Pascal Q8 alongside (`:1279-1287`, `SAGUARO_Q8_SM60`/`SAGUARO_SM61_Q8ROWS1`), parity harness `mmvq_multi_parity` (`engines/qfn/CMakeLists.txt:1320-1325`). Their `STRATA_Q8_V70` Turing extension (+2% decode, opt-in, Volta-only) confirms the direction; ours is already default-on where theirs is opt-in. |
| 9433 | IDEA-M | section 2.4. |
| 9429 | NOT-APPLICABLE | SYCL Windows UMA Level Zero expert cache; no SYCL in our build - `engines/qfn/sycl/` absent, `SAGUARO_ENABLE_SYCL` mutually exclusive with CUDA/HIP (`engines/qfn/CMakeLists.txt:24-29`). |
| 9428 | NOT-APPLICABLE | SYCL xmxg Xe2 threshold (Arc 1470); same - no SYCL, no Arc. |
| 9421 | STATUS-ONLY | separate K/V flags for asymmetric KVarN; follow-up to #9221 (KVarN, already STATUS-ONLY from 12-11); our shipped asymmetric direction is the hybrid `--kv k8v4` precedent (`engines/qfn/include/strata/core/layer.hpp:545`). |
| 9420 | IDEA-L, WATCH | section 2.5. |
| 9404 | FOR-1.3.8, PORT-S | section 2.2. |
| 9311 | STATUS-ONLY | native FITQ 1.0 CUDA engine - the 12-11 survey's carry. |
| 9221 | STATUS-ONLY | experimental KVarN 2-8 bit KV + FP16 tail - the 12-11 survey's carry; `k8v4` hybrid precedent above. |
| 9141 | STATUS-ONLY | consolidated CUDA Tier-1/Tier-2 - the 12-11 survey's carry. |
| 8919 | STATUS-ONLY | AUTO NO-BORROW - the 12-09 survey's carry. |
| 8877 | STATUS-ONLY | STRATA_RDNA23 (RX 6700/6750 XT) - the 12-09 carry; no Navi 22 card here. |
| 8738 | STATUS-ONLY | int8 prompt kernels for IQ downs - the 12-09 carry. |
| 8682 | NOT-APPLICABLE | their TUI's explicit-MTP setup for local Qwen4 GGUF; TUI house skip. |
| 7798 | NOT-APPLICABLE | NVFP4 conversion tool; no NVFP4-capable card in the fleet (P40/T4 predate FP4). |
| 7136 | NOT-APPLICABLE | closed-loop RL harness (Harbor/OpenEnv); our logprobs exist (`serve/frontend.py:843`) but raw token_ids do not, and there is no RL training on the fleet. |
| 4222 | NOT-APPLICABLE | the tools+response_format 400 exists only against THEIR live token mask; we have no token mask - `serve/response_schema.py:1` is explicit: "Bounded, post-generation JSON Schema validation. This is not constrained decoding." - so the 400 class does not exist here. Revisit only if #3800's mask is ever ported. |
| 3800 | IDEA-L, WATCH | token-mask constrained decoding (MTP drafts survive); ours is post-generation validation only (`response_schema.py`); a large reimplementation in their engine (q4lite, not qfn); the 502-retry class is a structured-output-client UX matter, no fleet crash/speed item. Watch. |
| 3551 | NOT-APPLICABLE | opt-in CUDA+HIP hybrid build; no mixed-vendor host in the fleet, and our SYCL/CUDA/HIP backends are mutually exclusive (`engines/qfn/CMakeLists.txt:24-29`). |

### 3.2 Project Maya - 4 PRs, plus the main gap

| PR | Verdict | Reason (this tree) |
|----|---------|--------------------|
| 1687 | ALREADY-HAVE (+ low CHECK) | optional Metal conversation snapshot slots - the disk half of the #941 port, merged into this tree via `a9a359a738`: `SAGUARO_METAL_SLOTS` (`src/metal/serve.cpp:127`), `slot_snapshot_size/save/load` (`:322-330`), the `slot_index`/`slot_state`/`slot_metal` headers and `glm_prefix_snapshot.hpp`. CHECK (low): upstream split #941 into #941+#1687 in-window; the split should not change content (the port verified byte-identity with `8aa2a54c5` at port time), but diff #1687's head against our merged union once (open question 7). |
| 1644 | NOT-APPLICABLE | docs-only: the first MAYA_Q4_GPU_SCALE run on a >80-CU card (RTX 4090) - a measurement record, no code; no 4090 in the fleet. |
| 1590 | ALREADY-HAVE | DS4 decode windows as CUDA graphs - ported at `d2e72e25aa` (`SAGUARO_DS4_GRAPHS`, opt-in off; `src/ds4/ds4_model.cu:20` and the window-shape site `:20913`). |
| 941 | ALREADY-HAVE | preserve prompt state on interrupted Metal requests - merged via `a9a359a738`: the PAUSE-keep wire (`serve/server.py:2661-2662` "a cancelled / disconnected request: PAUSE keep, so the engine keeps the conversation", the write at `:2969`; `src/metal/serve.cpp:57/69/531` the `pause_keep` flag and its gate). The review's M1 - the pair-ending prompt's last forward changes shape T=1 -> T=2 - is the manager's Mac batch, carried (section 4). |

**Main gap, v1.2.13** (`c3aeeefda9..b770796804`, five commits, 12-11 10:53-15:13 PST - before the window opens,
new to every past survey; title-level triage only, diffs not fetched per the 0.4 rule):

- `43e682651b` cmake: `/clang:-mf16c` for `/arch:AVX` kernels under IntelLLVM/clang-cl on Windows -
  NOT-APPLICABLE (our Windows lane does not build with IntelLLVM; no f16c issue recorded here).
- `3479f4d1ba` serve: fix Monitor link, shared memory and labels on AMD/Thunderbolt/APU GPUs - CHECK: the only
  item with a pointer into our tree - `serve/gpu_map.py` carries no thunderbolt/uma/gtt labels; whether the
  Monitor link/shared-memory fix is relevant is unread at title level (open question 2).
- `7dff3904f5` sycl: maya-hy4 memory.cpp link + GLM cooperative-launch compat stubs - NOT-APPLICABLE (SYCL).
- `6dc669a89f` / `b770796804` Release v1.2.13 VERSION/CHANGELOG - NOT-APPLICABLE (release choreography).

### 3.3 PolyStrata - 6 open PRs updated in-window

| PR | Verdict | Reason (this tree) |
|----|---------|--------------------|
| 674 | IDEA-M | section 2.3 - the hesitation-loop wrap; our guard catches exact periodicity only, the wrap machinery is already here. |
| 673 | ALREADY-HAVE (note) | RX 7900 XTX IQ3_XXS benchmark result under the strata bench protocol - their numbers, their card, no action; their `STRATA_QWEN4_DRAFT_HEAD2` is our `SAGUARO_MTP_HEAD2` (`engines/qfn/src/core/mtp.cpp:709-713`, `:912` - the comment names the PolyStrata origin). |
| 661 | NOT-APPLICABLE | SYCL: Qwen4 draft block (MTP) default-on; no SYCL in our build. |
| 660 | CHECK | "a token's bits are the same with guesses as without" - their SYCL verify-window bit-stability fix. The bit-stability QUESTION is engine-general: audit whether our verify-window routing keeps token identity with and without drafts (`engines/qfn/src/core/verify.cpp:2454-2475`, the window routing opened this session). CPU-only audit; if it finds a bug the item moves to section 1. |
| 659 | NOT-APPLICABLE | SYCL: link and pass tests; no SYCL. |
| 630 | NOT-APPLICABLE | SYCL: Qwen4-35B-A3B; no SYCL. |

## 4. GPU work for the manager

**This run owes none** - survey only; nothing built, nothing run on a card, no GPU touched.

Card-gated value IF the section 1/2 items are ported:

- #9436: Windows gfx1201 A/B - bare `--prefill auto` at 6144 vs 16384, prompt tok/s at 8K and 31K, plus a
  commit-charge watch (the 6144's origin).
- #9404: T4 A/B - `--mtp-q4 head` off/on decode tok/s, and a min-p 0.5 confirmation on our Q8G path.
- #9433: Windows X3D A/B - decode window ms, CPU expert time.
- #9420: two-card, only if EP2 is ever revived.
- #9449: NO card needed - the sizing fix is verifiable by a CPU unit test.

Carried, not from this run: the #941 port's Mac batch (the M1 pair-ending-prompt T=2 gate, the KL checks, the
metal ctest suite) - the port merged into the tree at `a9a359a738` "passed review", and its REVIEW-RESULT leaves
the card gate to the manager.

## 5. Open questions

1. **Input reconstruction**: the plan's input files are absent and the plan's clones unreachable (run rules);
   lists rebuilt with gh + git fetch. Counts 28/4/6 vs the plan's 27/4/6 - the 28th is #9452 (created 05:46:30Z,
   after the manager's files would have been generated). If the canonical list differs, re-diff.
2. **Maya main's v1.2.13** moved between the 12-11 survey's fetch and this run, all five commits before the
   window opens: title-level triage only (3.2). #3479f4d1ba is the only item with a pointer into our tree
   (gpu_map labels); its diff is owed a read only if the manager wants the Monitor/shared-memory fix evaluated.
3. **#9449's 1.3.7 slot**: today's fleet does not trigger the phantom-slot condition (T4/P40/9070XT/Mac all size
   under 10,240 slots; Metal has its own 1500 cap, `generate.cpp:8401`) - is the one-line defensive cap worth a
   1.3.7 slot, or does it carry to 1.3.8? Flagged FOR-1.3.7 as capacity class; the manager's call.
4. **#9436/#9433's value depends on Windows hosts** (gfx1201 / X3D) being in the fleet - neither is on the
   plan's hardware list.
5. **#9404's min-p semantics**: their hardcoded 0.5 vs our `--spec-min-p` default 0.0 (`generate.cpp:975`) -
   confirm the intended semantics before exposing the run-config key; do not import their default.
6. **int-137a is mid-integration** (2/13 merges as of 12-11 21:52 PST): the section 1/2 items land after the
   137a cut or carry to the next integration.
7. **#941/#1687 split CHECK (low)**: diff #1687's head against our merged union once; the split should not change
   content (byte-identity with `8aa2a54c5` verified at port time).

## 6. Licensing

Strata and PolyStrata are MIT: the section 1/2 ports (#9449, #9436, #9404, #674) add a credit line to NOTICE at
port time - NOTICE already carries both projects' credits from past ports. Project Maya is under the Attribution
License: idea only - #941/#1687/#1590 are already in the tree as credited ports (`a9a359a738`, `d2e72e25aa`), and
nothing new from Maya is ported this window.

---

Run rules observed: read-only in-worktree, relative paths only, nothing outside the worktree read/listed/written
(the plan's `/data/llm/ref/*` and `/data/llm/maya` clones untouched); no `cd`, `git stash`, `pkill -f`,
`pgrep -f`; no sub-agents; no GPU, no engine, no build; working data under `scratch/upstream-1212/` only
(gitignored); `PLAN-up-smp-1212.md` left uncommitted per the plan; this REPORT force-added named-path past the
shared `info/exclude` that names it (the house way, cf. `3ed8498dad`); no attribution lines.