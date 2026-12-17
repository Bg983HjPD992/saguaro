# PLAN-migration - from today's code to ARCH-saguaro without losing speed or features (round 4, 2026-12-15)

Base: `saguaro/q1-int-1310d` aaf9e5805a (1.3.10-beta.2). Decisions: DECISIONS.md D-001..D-038. Earlier rounds:
PLAN-migration-r1.md .. -r3.md.

Rules for every phase:
- **Numbered work items.** Each item in a phase is a required item for VER-6. A review lists every one as done
  (commit) or missing; a missing or "deferred" item = FIX-FIRST; a weakened test goes to the manager
  (plans/REVIEW-TEMPLATE.md).
- **New code lands as libraries.** New runtime code (mem/, conv/ claims, sched/ policies, config/) is a library with
  its own unit tests from its first commit. Until P4 it is called from today's `main()`, never written into `main()`'s
  lambdas (ARCH 0). So P4 moves only today's code, not P3's.
- **Card numbers** come from clean build dirs with matching tree stamps (gate GS, PERF-8, D-028).
- **Tests** are tagged with rule ids. A DECIDED rule whose phase has not landed carries `pending: Pn` in spec.lock
  (VER-1).

Round-4 changes from round 3:
- **Order (B4).** P2 now carries P2a, the typed settings + tuning-table generator, and the pure planner, so P3 has
  what it needs. P3 gets the interim line protocol (ARCH 1.2) and does not wait for P5's wire.
- **1.3.10 work.** The tree stamp + clean rebuild on any tree change are 1.3.10 work (D-028, D-029, D-037;
  plans/q1/build-stamp-1310, in flight). DS4/GLM refusal paths are fixed in 1.3.10 (paul-kv-giveway-164k-2 item E,
  D-036). Per-object freshness (BLD-5) is the P1 follow-up.
- **Harness.** Card-harness consolidation (ARCH 15.1): GS + GM in P0, G0-G4 in P1.
- **Residency.** Counters only in P5; the weighting is conditional on them (S-7).
- **Hours.** Calibrated against finished jobs (next section).

## Calibration: comparable finished jobs

Wall hours from coder start to review verdict, from sup/events.log. One local agent per job; its own builds and CPU
tests are included, card time is not.

| Size | Job (date) | What it was | Hours |
|---|---|---|---:|
| S | arch14-handshake (12-07) | engine handshake probe | 0.95 |
| S | int-1310d (12-15) | integration merge of a release branch | 0.85 |
| S | a9-deletions-2 (12-05) | a batch of A9 deletions | 1.1 |
| S | bl10-bg-writer-helper (12-05) | background save writer helper | 1.4 |
| S | bl1-glm-beside-stream (12-05) | GLM read beside under streaming, step 1 | 1.75 |
| M | bl30-qfn-ram-plan (12-06) | QFN host-RAM planner (priority order) | 2.6 |
| M | bl31-qfn-ram-pressure (12-06) | QFN RAM pressure response | 3.4 |
| M | g21-glm-elastic-streaming (12-02) | GLM elastic state under streaming | 3.5 |
| M | batch-admit-fallback (12-07) | admission fallback path + tests | 4.2 |
| M | lp1-loop-adapter (12-09) | loop-guard adapter | 4.4 |
| M | g7-mm3-elastic (11-29) | MM3 elastic by default + host K/V growth | 4.9 |
| M | s8-ds4-park-offthread (11-30) | DS4 parking off the scheduler thread | 5.0 |
| M | kv-vram-elastic (12-07) | QFN resident K/V filling spare VRAM | 5.5 |
| L | qwen4-ep-build (12-15) | Qwen4 expert parallel across 4 T4s, 7 design steps | 8.4 |
| L | solo-loop-removal (12-11) | ~1,400 lines out of generate.cpp, callers moved | 8.9 |

Units used below:
- **S = 1-2 h, M = 3-5.5 h, L = 8-9 h.**
- Rework factor x1.3 on the high end. paul-kv-giveway-164k needed a second coder round after FIX-FIRST (-2: +0.75 h
  coder + review).
- Each phase total = sum of its job units (low) .. sum x 1.3 (high).
- No further deflation: these units are actuals. The "estimates run ~10x high" rule was about guessed days/weeks; this
  plan does not guess, it counts jobs.

Wall clock: ~130 jobs at the measured median of ~3.5 h is ~450 agent-hours of work. With the usual 4-6 agents (mangonel
4, mortar 1, Paul 1), that is roughly 80-190 h of continuous running, plus review queues and card time.

## Gates

| Gate | What | Applies to |
|---|---|---|
| GS stamp | the binary's tree stamp equals its tree's; the clean-build marker present; no FORCED, no Turbo, `ignore_machine_profile: true` (ARCH 14.1, 15.1) | every card gate, from P0 |
| G0 build-identical | `.text/.rodata/.nv_fatbin` + kernel list equal (eq-compare method) | pure moves with identical flags (not the CMake unification step) |
| G1 greedy-identical | fixed prompt set (short, 32K, 120K, picture), tokens identical; from P2 on also the ledger's per-card table equal | E0 (QFN/Qwen4 on CUDA) |
| G2 KL | KL <= 1.5x base-vs-base floor; rounding-order kernels vs BF16 (DET-2) | E1 engines, HIP QFN, any math change |
| G3 speed | clock-locked, interleaved, 2 loads per arm, the PERF-3 row of the host + model: 1/2/4 conversations, 8K/32K reads, TTFT under load, **decode during a 65K read**, lone chat after a neighbour, resume, edits; none slower beyond same-build noise ~3-5 % (PERF-1) | anything that can move speed |
| G4 feature | save -> restart -> restore, exit within budget, 1M smoke, pictures, drafting, give-way to apps, ranks, Turbo per chat | behaviour steps |
| GM memory | VER-4 per engine on each production config (DS4 and GLM included from P0, D-036); 1M from a per-release saved file; reconcile within D-007 bounds at load / after 1M / after give-way / after drop (from P2) | every phase |
| CI | build matrix: CUDA 12.x (sm_60..sm_120 + PTX) + 13.x (sm_75..current + PTX), HIP gfx906/90a/1030/1100/1151/1201, Metal, Windows (clang-cl C++ + MSVC as nvcc host, CUDA + HIP); host suites; L0/L1; spec trace + lock; lints (layering, raw alloc with allowlist, no-include-source, stdout, Turbo); `tests/perf/step_overhead`; nightly touch-each-input | every commit |

Hosts:
- mangonel 4xT4 (sm_75, AVX1, CUDA 13.x);
- mortar 9070 XT (HIP; test protocol);
- paulish P40 (sm_61, CUDA 12.x; idle only);
- the Mac (QFN Metal, gated with QFN from P2, ARCH 17.1).

Each phase ends in a prerelease on `/opt/llm/saguaro-beta` everywhere via the stock update (which from 1.3.10 rebuilds
clean on a tree change), then a release. Release labels:

| Phase | Release |
|---|---|
| P0 | 1.3.10 / 1.3.11 |
| P1 | 1.4.0-rc1 |
| P2 | 1.4.0-rc2 |
| P3 | **1.4.0** (the memory fix) |
| P4 | 1.4.1 |
| P5 | 1.4.2 |
| P6 | 1.4.3 |
| P7 | 1.4.4 .. 1.4.10 (one engine each) |
| P8, P9, P11 | 1.4.x (P11 completes inside 1.4, so the Windows prebuilt of D-015 is in 1.4) |
| P10 | 1.5.0 |

## Phases

### 1.3.10 work already in flight (counted elsewhere, listed so the conformance check sees it)
- build-stamp-1310 (D-028, D-029, D-037): the tree stamp; `--update` clean rebuild on any tree change; harness refusal.
- paul-kv-giveway-164k-2 item E (D-036): the DS4 and GLM refusal-while-cache-holds paths.

### P0 - Spec in force + harness core (1.3.x, now) - 14-34 h (S x2, M x4)
1. DECISIONS.md live; `tools/spec/trace.py`; `spec.lock` with `pending: Pn` lines; `@rule` tags on existing tests (M).
2. `tools/gate/run.py` with GS (stamp, clean marker, no FORCED/Turbo) and the GPU-claim and clock-lock checks, built
   on tools/card_tests/cardrun.py (M).
3. The GM step per engine in tools/release_gate.py: 200K + max_context + restores + two long + the impossible config;
   names the engine; DS4 and GLM included; the 1M saved file prepared once per release (M).
4. Replace `test_a_refusal_with_nothing_running_fails_the_request_honestly` (serve/test_batch_admit_fallback.py:178)
   with "the request is answered" (S).
5. Review conformance: the template's "rules checked" line and "Plan conformance" table. A lint in sup/ fails a review
   without the table, or with MERGE while a row says missing/deferred (S).
6. **Agent-gap p90** (D-027): `tools/measure/agent_gaps.py` over 14+ days of mangonel + mortar production server
   logs. It pairs each reply end with the same conversation's next request, by the server's session/history hash. It
   reports p50/p90/p99 and n per family and per client kind (opencode, Hermes, web UI). REPORT-agent-gaps.md; the
   rounded p90 becomes `recent_s` in a DECISIONS entry (M).

- Exit: CI shows rule coverage with the pending list; GS + GM run on all four hosts against 1.3.10, every production
  engine; REPORT-agent-gaps.md.
- Deleted: nothing.

### P1 - Foundation, no behaviour change (1.4.0-rc1) - 62-127 h (S x8, M x10, L x3)
1. A9 3.1 deletions in batches: dsv41, engines/qfn/serve + the extract tool, setup_mac.py, duplicate dev utilities,
   ref/, the ggml duplicate, legacy env fallbacks (S x4).
2. Delete the SYCL `maya-ik2` target and its CPU-lane copy (D-016) (S).
3. One CMake: QFN out of ExternalProject (CMakeLists.txt:2811, 2845). Gate: **G1 + G3**, not G0, because the flags
   change (review minor 4) (L).
4. One hip_compat (M).
5. Windows CI for runtime + every family, CUDA and HIP (D-015, D-021). It starts compile-only for what builds today
   (qfn, vision-qfn, glm, ds4, mm3; docs/WINDOWS.md:9-11); hy4, ik2, ling are made to compile here (M x3). CI builds
   what ships.
6. Both CUDA toolchains in CI, with PTX for the unknown-card path (D-014) (M).
7. The ~45 source-text tests become behaviour tests (M x2).
8. `gpu::fake` + `models/fake` + `saguaro-fake`, including NUMA nodes and a TTM limit on the fake host (L).
9. The layering lint, warn-only (S).
10. **BLD-4:** `saguaro_kernel_variants()` replaces the 11 `*_qwen4.cu` wrappers (engines/qfn/CMakeLists.txt:690-731,
    878, 1103, 1113, 2429, 2706-2729, 3085), the CPU-lane rows (src/kernels/cpu/iq2v_rows_z.cpp:5, iq3v_rows_z.cpp:5)
    and `mmq_nvfp4_w4a4.cu:18`. Gate G0 after replicating each target's flags exactly (M).
11. The no-include-source lint with its expiring test allowlist (S).
12. **BLD-1:** every generated file via `add_custom_command` with full DEPENDS; Ninja everywhere; nightly
    `touch_each_input` (M).
13. **BLD-5 per-object freshness:** compiler launcher + per-TU hash section + link manifest + `stamp.py verify` object
    by object; the stale-object test (L).
14. Fold G0-G4 under `tools/gate/run.py` (ARCH 15.1) (M).
15. **stdout fd swap** + the stdout lint in the engines (ARCH 1) (S).

- Exit:
  - G1 + G3 on QFN for the CMake step; G0 for the variant step; G2 short KL GLM + DS4;
  - CI green on every backend and on Windows;
  - touch-each-input passes; a stale object is refused by `stamp.py verify`.
- Deleted: ~70K lines; the SYCL target; the 11 wrapper `.cu` files.

### P2 - Ledger (observe-only) + P2a settings/tuning + the pure planner, in QFN (1.4.0-rc2) - 34-67 h (S x3, M x5, L x2)
1. `runtime/mem` Ledger library + CUDA/HIP backends + the Metal backend under metal_compat (ARCH 14) (L).
2. Named overheads measured at load (D-007) (M).
3. Reconcile per platform (ARCH 5.1 table; Windows approximate) and the leak detector (M).
4. Route every QFN allocation through the ledger with owner tags; raw-allocation lint for engines/qfn, the allowlist
   for the rest (L).
5. `/metrics` per owner; the load table (S).
6. **P2a:** `config/settings.toml` + validator + the env ban for new keys, with the keys P3-P5 need (`force_config`,
   `memory_mode`, `ram_cap_mib`, `vram_cap_mib`, `full_context_conversations`, `turbo`, `ignore_machine_profile`) (M).
7. **P2a:** the tuning-table generator with the policy constants (`answer_reserve`, `recent_s` from P0, rank weights,
   `age_step_s`, the give-way order) (M).
8. The pure `mem::Planner` library + `--plan` (no admission change yet), with NUMA nodes, memory kinds, TTM and the
   Metal limit (CTX-3a) (M).
9. The planner report on all four production configs: valid/invalid with numbers (rv-Q4) (S).
10. The Mac in the gate set for QFN from this phase (S).

- Exit:
  - G0/G1 + G3; reconcile within 64 MiB/card and 256 MiB host on Linux and the Mac (the gate fails above; Windows
    warns);
  - the load table matches per-process use;
  - REPORT-planner-production.md lists each production config valid or invalid. Invalid ones go to the manager before
    P3 ships, with the CTX-8 offer text ready.

### P2.5 - Remap-binding micro-benchmark - 3-7 h (M) + ~40 min card time per host
1. ARCH 20 tool and measurements incl. 5a; Linux T4 x2 sockets, P40, mortar; Windows CUDA when a card is available.

- Exit: REPORT-vmm-remap.md with a verdict per backend and OS.
- It may run any time after P0 and must finish before P3 item 6.

### P3 - Planner in force, claims, conversation-owned K/V, modes, loans in QFN (1.4.0) - 60-114 h (S x1, M x9, L x4)
Entry: P2 shipped; P2.5 verdict; the 1.3.10 fixes' tests pass.
1. Claims with `answer_reserve` from the tuning table; config validity at load (stop on invalid) and in setup (offer
   the suggestion) (M).
2. Broker + the compiled give-way table + its pinned-order test (D-002) (L).
3. Evictables: experts (rank 5/7), PLE (4), idle by `recent_s` (3/6), parked/saved (1); page cache (2);
   `saguaro_return_after_give_total` (L).
4. Pauses via the park/restore path (D-001); displacement by base rank with the 30 s grace (inert until P5 brings ranks;
   all requests are rank 5); **the equal-rank deadlock break** (D-030) (M).
5. **Interim line protocol** BPAUSE/BRESUME/BWAIT + QE handling as heartbeats; replay test (ARCH 1.2) (M).
6. Conversation-owned state; binding probe at load; remap or pointer table per P2.5; the pointer-table A/B where chosen
   (> 0.5 % to Ken, D-025) (L).
7. `mem` thread pre-grow; `HostArena` per NUMA node (no host registration on the step path);
   `tests/perf/step_overhead` (PERF-9) (M).
8. Shared/dedicated modes; the pin check incl. VmPin; stop + force continues shared (D-008, D-020) (M).
9. **Force** (CTX-7): settings key, plan result, load line, `/metrics`, `/health`; gate refusal (M).
10. Vision loan per D-031: planned peak, taken from rank 7 at an encode, not reclaimable during it, the counted wait;
    overrun path (D-026); server-side scaling to the tower maximum (M).
11. Foreign-pressure give-back and regrow (mortar); the model-unloaded wait instead of `gpu_busy` (D-038) (M).
12. **CTX-8 update check** in SG's `--update`: plan before switch; terminal offer; unattended stop with the old release
    running (D-033) (M).
13. Delete the solo session and the BGEN -> GEN 1 rewrite (G:24408-24427), `solo_vram_fit` (G:7521/17539),
    `SAGUARO_ELASTIC_SLOTS_MIB` (G:7099/16958), `give_floor` (G:16864), the refusal texts (G:18174-18178,
    18265-18268, 25128-25141), QE's EngineOutOfVram/Ram (QE:350-391) and GpuBusy (QE:413) (L).
14. The memory pieces built as libraries (mem/, conv/claims) with unit tests; `main()` only calls them (S, review
    check).

- Exit:
  - L1 tests: Paul 164K; two growing to exhaustion; the equal-rank break forced and unforced; parked resume with no
    duplicate token; no refusal path; impossible config rejected; dedicated pin failure; forced continues shared;
    game pressure with continuous heartbeats; unloaded-model wait; vision wait + overrun + >2x; CTX-8's three branches.
  - GM on all hosts incl. the Mac; G1; G3 incl. decode during a 65K read and a lone chat at solo speed from every
    origin; G4.
  - `step_overhead` within budget; `saguaro_grow_stall_total` 0 in G3.
- Risk: high (production). Each commit passes G1 on the fakes' equivalent; card G1 per batch.

### P4 - QFN `main()` split into runtime units (1.4.1) - 45-95 h (L x6 .. x8; moves)
1. DESIGN-1.4 step 4 aimed at ARCH units (sched/, conv/, spec/, sample/, serve/); explicit state structs; one unit
   per commit; moves separate from changes. Comparable: solo-loop-removal moved ~1,400 lines with callers in 8.9 h;
   `main()` is ~27.7K lines in ~8 units.
2. clang-cl on Windows for the new units (D-021).

- Exit: G0 per commit where flags are unchanged, else G1 + G3 per 3-4 commits; main.cpp ~100-200 lines; Windows CI
  green; the Mac gated.

### P5 - Wire 3, ranks, engine-side placement, closed errors (1.4.2) - 39-72 h (S x3, M x4, L x3)
1. wire/schema.toml + generated codecs, binary TOKEN frames (M).
2. The two-stage handshake (D-006) (S).
3. EngineClient (from QE) (L).
4. **Ranks 0-9** end to end: Principal ceiling (5 default), the lowering-only header `X-Saguaro-Rank`/`rank` (opencode
   2, Hermes 4, browser 5; D-035), the server queue in rank order, the engine RankPolicy (aging for admission only,
   base rank after, the grace, rank-0 idle rule), heartbeats with queue position + reason, the optional client
   deadline -> `wait_expired` (D-004, D-009, D-018, D-032) (L).
5. `pick_slot` (QE:2965) and its tests deleted; continuation identity + mode in the engine (PLAN-conversation-identity
   folded in); placement facts to logs, metrics and the context panel (L).
6. serve/errors.py + one envelope + the ERR lint; SCHED-11a keep-alive for non-streaming requests (M).
7. LegacyDriver for unported engines (M).
8. Per-rank expert counters (SCHED-7) (S).
9. Fuzz target + replay tests (M).
10. Delete P3's interim line protocol once wire 3 carries `paused`/`resumed` (S).

- Exit: transcript goldens + fuzz clean; L1 rank/displacement/grace/lowering tests incl. the rank-8-vs-lifted-agents
  case; serve suite on saguaro-fake; G1/G3 QFN (prefix-reuse hit rate equal on the agent replay); G4 ranks; counters
  present.
- Deleted: QE's line parser, slot bookkeeping, FairLock's three classes.
- **Conditional (S-7):** if the counters show the high rank >= 5 points below the low ranks on the real mix, build
  the weighting seam + the D-022 A/B (8-14 h + card time). It is not in the total.

### P6 - Configuration by design + capability classes + Turbo (1.4.3) - 55-94 h (M x5, L x5)
1. config/settings.toml complete (M).
2. tuning/*.toml for every family with the class tree; capabilities declared per class, not inherited; tuning cuts
   (CFG-5) (L).
3. The kernel registry by needed capabilities + fat-binary targets (L).
4. Machine profile + one calibrate driver replacing tools/calibrate*.py and qfn_calibrate.py, with the guardrails and
   tuning-ABI validity (D-024, S-16) (L).
5. names.csv classification of the ~2,424 names (Ken reviews behaviour-changing deletions) (L).
6. Today's arch tables (arch_defaults.cpp, nv_defaults.cpp) become rows; the exact-cc matching (nv_defaults.cpp:18-21)
   goes (M).
7. The CFG-7 completeness test (M).
8. **Turbo** registry + per-chat opt-in + config availability/level + labels + mode-tagged caches (D-034). The mortar
   GLM config migrates to `turbo: {available: true, level: {drop: 3}}` (M).
9. Exact-distribution verify, both methods chosen by the temperature table, + the statistical test (L).
10. Live configs migrated by the stock update; no overrides in production configs (gate check) (M).

- Exit:
  - the resolved table equals today's effective values on each production config (except listed deletions);
  - G1; G3 where a path changed;
  - an sm_86/89 fake device resolves to a complete row; an sm_100 fake gets no wgmma kernel;
  - the statistical drafting test passes;
  - a stale-ABI profile is ignored; a lossy profile field is rejected;
  - Turbo: chats start off, no button when unavailable, caches never cross.

### P7 - Engines onto the runtime, one release each (1.4.4-1.4.10) - 102-157 h
| Engine | Units | h | Notes / gate |
|---|---|---:|---|
| GLM kernels merge (A9 2.1) | L x2 | 16-24 | preregistered G3; a slower file stays in models/glm |
| DS4 + ERNIE | L x3 | 24-35 | ARCH 18 mapping; G2 + G3 at the DS4 1214 + xs2 row + GM + decode during a 32K read |
| GLM port | L x2 | 16-24 | ARCH 19: SeqView, `SAGUARO_GLM_BESIDE_STREAM` deleted; 65K read-beside A/B; 8-sequence cap gone |
| MM3 | L x2 | 16-24 | TP plan; saves under TP |
| Hy4 | L + M | 11-19 | CPU-lane copy merge; AVX1 parity |
| IK2 | L + M | 11-19 | `kParMax` gone |
| Ling | L | 8-12 | last |

- Exit per engine:
  - parity matrix row (A2 R1-R19): no cell worse;
  - G2, G3, G4, GM, GS;
  - Windows (clang-cl) build; the engine's raw-allocation allowlist entry removed;
  - its per-model kernel copies on `saguaro_kernel_variants` or templates;
  - Windows support level in docs (D-015).
- Deleted at the end: LegacyDriver, SRV StrataEngine, GEN/STOP/WRAP/PAUSE, `include/maya`, every `SAGUARO_*_SLOT_DIR`.

### P8 - One sampler, one picture ABI, one artifact reader (1.4.x) - 32-69 h
1. One sampler (A9 2.6) (L).
2. IMG1 + one preprocessor base (M).
3. `artifact::Source` + adapters (StrataSource, Ds4Source, Hy4Source, Mm3Source, QfnSource, GgufSource + sidecar
   index) with golden manifest tests (M x6).
4. The SGPK writer for new packs (setup); no forced repack (S-21) (M).

- Exit: greedy identical per engine (seeded outputs change once, release note); vision suites; every existing pack
  loads unchanged; a new SGPK pack loads at the same speed (G3 load time).

### P9 - One parallel plan + collectives (1.4.x) - 25-45 h
1. `exec::choose` (L).
2. `exec::Comm` implementations: NCCL/RCCL, peer, host bounce (L).
3. Each engine switched only where its G3 is at least today's (M x3).

- Exit: `exec::choose` equals today's live placements (or better, G3) on every host; G2.

### P10 - GLM and IK2 Metal onto the runtime (1.5.0) - 19-30 h
1. src/metal (GLM) and src/ik2/metal onto `gpu::`/`mem::` Metal (L x2).
2. Pointer-table rows; heaps for dedicated mode (M).

- Exit: Mac gate (G1/G2, G3, GM at low memory) for GLM and IK2.
- QFN on the Mac is already on the runtime from P2-P4 (ARCH 17.1).

### P11 - Server split + auth seam; one setup (1.4.x, beside from P5) - 46-96 h
1. Server split per ARCH 16: ten modules, move-only commits, serve suite green each (S x5 + M x5).
2. Setup: Family descriptors; fit = `--plan` (deletes the six Python fit models) (L).
3. Toolchain check per card set (D-014) (S).
4. Calibration writes the machine profile (M).
5. OS preparation for dedicated mode (D-020): LimitMEMLOCK, the Windows privilege check, the Mac wired limit; the VS
   clang component check (D-021) (M).
6. Prebuilt packages (two CUDA, Windows) (L).
7. A Windows fresh install, with the 12-09 tester's setup as the reference (M).

- Exit: serve suite; page smoke; fresh install via the stock setup on every host + Windows.

**Total: ~535-1,110 agent-hours.** It is the sum of the phases above, calibrated job by job against the comparables.
Earlier rounds: round 3 675-1,125, round 2 625-1,035, round 1 545-920.
- The low end is lower than round 3's because the units are now actuals.
- The high end holds because round 4 adds per-object freshness, the harness, the planner report, the update check,
  the interim protocol, the artifact adapters and the server-split detail.
- The conditional residency weighting (8-14 h) is not included.
- Read the low end as likely when reviews pass first time, the high end when a third of the jobs need a second round.

**Card time is extra.** Per gate round per host: mangonel 3-5 h, mortar 2-3 h, Paul 2-4 h (idle only), the Mac 3-5 h,
each including GM's 1M step from the per-release saved file. ~20 gate rounds (P0-P6, P7 x7, P8-P11) make roughly
200-340 card-hours in total, spread over the hosts.

## Critical path

P0 -> P1 -> P2 (+P2a, planner) -> P3 -> P4 -> P5 -> P6 -> P7 (engine by engine). Off the critical path:
- P2.5 beside, any time after P0 and before P3 item 6;
- P11 from P5;
- P8/P9 filling P7's gaps;
- P10 last.

QFN users, the Mac included, get the guarantee at P3 (1.4.0); other engines one release at a time in P7, with their
1.3.10 interim fixes (D-036) holding GM until then.

## Risk register

| # | Risk | Where | Likelihood / impact | Guard |
|---|---|---|---|---|
| R1 | QFN slows or changes output in the split | P3, P4 | med / high | move-only commits, G0/G1 per commit, G3 per batch |
| R2 | Claims too conservative: fewer conversations at once than today on big-RAM hosts | P3 | med / med | claims are bookkeeping; 4-conversation G3 on mangonel; `answer_reserve` per family |
| R3 | Remap binding slow, unsafe with graphs, or stalls concurrent kernels | P2.5, P3 | med / high | ARCH 20 incl. 5a before P3; load-time probe; pointer tables with their own A/B; > 0.5 % to Ken (D-025) |
| R4 | HIP VMM differences | P2-P3 | med / med | mortar run of the benchmark; HIP fake tests |
| R5 | GLM decode loses speed in the kernel merge | P7 | med / high | preregistered A/B; per-file fallback |
| R6 | A multi-conversation behaviour is lost in a port | P7 | med / high | parity matrix per engine; ARCH 18/19 tables as checklists |
| R7 | Live configs lose a tuned switch | P6, P7 | med / high | resolved-table diff on each production config |
| R8 | Saved conversations dropped per engine | P3, P7 | certain / low | accepted (D-013); count logged, release note |
| R9 | Pascal (CUDA 12) / Metal builds break | all | med / med | both toolchains in CI every commit; the Mac gated with QFN from P2 |
| R10 | Tests weakened to pass | all | low / high | spec.lock; VER-6 conformance |
| R11 | Foreign VRAM use on mortar defeats a claim | P3 | med / med | pause path + regrow; L1 fault injection |
| R12 | Agents collide on the same files | P4, P7 | high / med | one unit per commit, lanes by area |
| R13 | Estimates overrun | all | med / low | each phase ships alone; units from actuals |
| R14 | Windows cannot compile the Maya engines' Linux-only code | P1, P7 | med / med | clang-cl for C++ (D-021); compile-only CI first; platform layer; support levels documented |
| R15 | Rank weights starve or barely affect lower ranks | P5 | med / med | L0 property tests on wait bounds; weights in the compiled table (D-018) |
| R16 | Dedicated mode pins too much on a host that also runs other services | P3 | med / med | shared default; dedicated opt-in; production hosts shared (D-020) |
| R17 | Capability classes mis-map an untested card into a kernel it cannot run | P6 | med / high | capabilities declared, never inherited; `a` kernels exact-class only; PTX fallback; CFG-7 checks fat-binary targets |
| R18 | Residency weighting churns the cache | P5+ | low / med | counters first; built only on a measured gap; off by default (S-7, D-022) |
| R19 | Vision overrun pushes K/V out | P3 | low / med | planned at max input; overrun absorbed in table order; >2x flagged (D-026, D-031) |
| R20 | Card numbers from a stale incremental build mislead a ship decision | now | happened / high | clean builds for every number (D-028); tree stamp + clean rebuild in 1.3.10 (D-029, D-037); per-object freshness in P1 (BLD-5); re-take any number from 12-15 incremental builds |
| R21 | Users force configs and report the stalls as bugs | P3+ | med / low | FORCED + shortfall on the load line, `/health`, `--report`; triage reads it first |
| R22 | The clean rebuild makes `--update` slow on every change | 1.3.10+ | certain / low | only when the tree changed; minutes, not hours; removed for card numbers once BLD-5 passes |
| R23 | The agent-gap p90 is skewed by our own agents | P0 | med / low | split by client kind; the return-after-give counter catches a short window |
| R24 | A review passes a change that skips required plan items | all | happened / high | numbered items per phase; the conformance lint (P0 item 5); FIX-FIRST |
| R25 | An update turns a production config invalid | P3 | med / high | P2 planner report on all four configs; CTX-8 never switches unattended on invalid (D-033) |
| R26 | NUMA-blind placement slows DMA across QPI | P3 | med / med | per-node capacity + HostArena per node (CTX-3a); G3 on mangonel (2+2 sockets) |
| R27 | ROCm pinned memory hits the TTM limit | P3 | high on mortar / med | capacity_pinned = TTM; bounce ring past it, logged; VmPin in the pin check |
| R28 | The hot path grows with the new runtime | P3-P6 | med / high | PERF-9 budget; CI `step_overhead`; `saguaro_step_host_seconds` in G3 |
| R29 | Removing per-request Turbo would lose a live feature | P6 | resolved | D-034: per chat stays, renamed; the mortar GLM config migrates with its level |
