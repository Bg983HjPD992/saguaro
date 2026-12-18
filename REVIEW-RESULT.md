VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - metal-unify-design (read-only review)

Scope: `git diff 16db01c3afc789de9333b71beee67760b140a1d2..HEAD` = one commit (3fb9e0e62c), two new files, +643/-0:
DESIGN-metal-unify.md (501 lines) + QUESTIONS-metal-unify.md (142 lines). Design only, as the plan demands ("DESIGN
ONLY, no code"): zero code files, zero test files, zero CMake files in the diff; serve/ untouched (qfn_engine.py and
server.py 0-line diffs - the generated-file rule trivially satisfied; no generator run owed); feature-OFF behaviour
trivially unchanged (no code path exists to change); locks/threads/stdout interleaving N/A (no code); no paths outside
the repo and no secrets (both docs scanned: no absolute paths, no URLs, no credentials - the only "token" hits are
"token_chain" and "512 tokens").

## Verification performed (CPU only, in-tree, relative paths)

Every load-bearing claim in the two docs was re-verified first-hand at this HEAD rather than carried on trust:

- **Inventory coverage and line totals - exact.** QM host C/C++/ObjC++/inc outside tests/ = 9,719 (DESIGN:170,212) ✓;
  window.cpp 3,900 with every cited section boundary landing on the cited code; stream.cpp+stream.h 1,153 ✓; mtl_rt.mm
  +.h 604 ✓; runtime.cpp 670 + runtime.hpp 135 + metal.hpp 44 ✓; arena_budget.h 213 ✓; prompt_chain.inc 430 ✓;
  stubs*.cpp 10 files 804 lines ✓ + missing.cpp 80 ✓; probe/ 406 ✓; gguf_lite 154 ✓; ref_quant 520 ✓; compat headers
  173 + 23 ✓; tests/ 5,710 ✓ (5,815 minus gyro_parity.sh 39 + serve_probe.py 66); src/metal 19 files 5,042 ✓ exact and
  every one of the 19 dispositioned; src/ik2/metal 5,518 ✓ exact (5,470 + CMakeLists 48) incl. kernels/ik2.metal 1,561
  ✓ and tests 601 ✓; generate.cpp 32,419 ✓ exact. The plan's file counts are the three-directory sums and reconcile
  exactly: 62 .cpp = 49 QM + 10 src/metal + 3 ik2; 17 .hpp = 2 + 9 + 6; 27 .metal = 26 QM + 1 ik2; 11 .h and 1 .mm are
  QM's. The design inventoried every file of all three directories (the five tools/*.py dev scripts other than
  gen_stubs.py carry no disposition; they are outside the plan's own counted scope, C-family files).
- **The three Metal CMake projects** ✓: QM/CMakeLists.txt:1-2 ("never part of the CUDA / HIP / SYCL builds", its own
  project()), src/ik2/metal/CMakeLists.txt:1-3 ("its own project; it reuses engines/qfn/metal's mtl_rt"), top
  CMakeLists.txt:113-117 (MAYA_ENABLE_METAL option + include cmake/metal_backend.cmake + return()) ✓;
  add_subdirectory(engines/qfn) at :3045/:3066 ✓.
- **The seam**: every cited call site verified exact - verify.cpp:863-866/:3668/:4197/:4260/:4378/:4942-4943/:5094 ✓,
  prefill.cpp:1664-1670/:7086 ✓ (engines/qfn/src/prefill/prefill.cpp), mtp.cpp:362-363/:2256/:2656 ✓,
  conversation_state.cpp:194-256/:588 ✓, conversation_snapshot.cpp:131-151 ✓, session.cpp:483 ✓,
  G:550/:3479-3488/:5079/:8898/:26478/:30851 ✓. The "~64 #if sites" (DESIGN:405) measured exactly: 17+5+22+2+6+12 = 64
  across verify/prefill/mtp/session/conversation_* ✓.
- **The live bug and its evidence** ✓: arena_regrow (window.cpp:3467-3478) has exactly the two cited callers - kv_room's
  fits-request path (:3528) and kv_fit's post-trim path (:3462) - nothing regrows the arena when K/V is freed; the
  idle-slot high-water quote is verbatim at window.cpp:3604-3606 ("an idle batch slot still holding the earlier
  204K-token conversation's 262144"); the refusal path is verbatim at generate.cpp:26473-26490 (window_kv_room,
  "refused: %s"); the wires-whole constraint verbatim at window.cpp:394-395; the M2 Max warn-storm measurement verbatim
  at window.cpp:3347-3351; the K/V grow log line at window.cpp:3444-3446 ✓; kv_room's measure-and-wait loop (up to 2 s)
  at window.cpp:3562-3584 ✓; the "arena is %.2f GB now" line the design tells the Mac agent to read ✓ (:3474-3475).
- **The shared-side mapping** ✓: broker.hpp FreeBytesFn :68, grow :95, external_pressure :179 ✓, regrow :188 ✓ (K/V
  first then experts, broker.hpp:6-8, per D-008); types.hpp:20 `Where::unified` ✓; pressure.hpp:246 PressureMonitor ✓;
  evictable.hpp:40 QuietPoint::decode_step_end ✓; reconcile.hpp:58 phys_footprint ✓; planner.hpp:18 capacity formula
  verbatim ("min(pool - OS allowance, recommendedMaxWorkingSet, the raised iogpu.wired_limit_mb)") ✓, MetalFacts :77 ✓,
  :270-295 ✓; expert_cache.hpp:41 profile / :100 ExpertCache ✓; expert_source.cpp:773-837 file tier ✓ +
  direct_file.cpp:309-311 F_NOCACHE ✓; conv/claims at runtime/conv/include/saguaro/conv/claims.hpp ✓;
  engines/qfn/src/artifact/gguf_reader.cpp ✓; dequant.hpp at engines/qfn/include/strata/artifact/ ✓; all four Mac
  pressure samplers exist as shared readers (kern.memorystatus_vm_pressure_level mac_memory.hpp:64 + window.cpp:3333,
  kern.memorystatus_level mac_memory.hpp:37, phys_footprint reconcile.hpp:58, vm.swapusage mac_memory.hpp:55) ✓;
  arena_budget.h pressure_step :166 / pressure_regrow_fits :185 / arena_fill_plan :199 / arena_keep :80 ✓; stream.h
  min_slots :48 / "Only between windows" :75 / grow_back :79 / hold_region :71 ✓; src/gpu/fake/compat ✓;
  runtime/mem/src/backend_cuda.cpp ✓; mtl_rt.mm:52 MTLCreateSystemDefaultDevice ✓; runtime.cpp:92-124 residency set ✓;
  mtl_rt.h:3-5 (no offline `metal` in the Command Line Tools) ✓; prompt_chain.inc:8-11 (M5 right-input layout,
  COOP_K4) ✓; serve.cpp:2 quote verbatim ✓; iq_host.cpp:3 + setup_host.cpp:2-4 "keep in step" ✓; ref_quant.cpp:2-3
  transcribed-from-dequant ✓; ik2_metal_engine.hpp:5-6 mirrors fast_token_launches (ik2_main.cu:5251) ✓; sampler.hpp:1-3
  ✓; metal_vram_parts hook at G:543-560 ✓; the untouched-mmap carves G:7463-7468/:7812-7818 ✓; the 1500-slot expert
  cache cap G:9602-9610 ✓; the disabled prompt loan G:12670-12677/:30922-30923 ✓; kvg_ensure/kvg_trim G:11674/:11801 ✓.
- **The reference-branch facts** ✓: saguaro/q1-mac-arena-fill is absent (git branch -a, local and remote); the three
  related branches exist with the exact cited hashes - mac-growback 8479f809e7 ✓, saguaro/q1-mac-kv-giveway b74405b7d8
  ✓, saguaro/q1-mac-arena-pressure d93fb1afe0 ✓.
- **The ref/ documents** ✓: ref/DECISIONS-ken-p3.md's last section is the Ken 12-18 "Metal in the same design and
  build" decision the plan cites ✓ (and its Q11 copy-binding + 12-16 over-allocation CHANGE match the design's usage
  ✓); ref/ARCH-saguaro.md sections 2.1-2.4/3/3.1/5.5/5.7/14 (gpu::Backend :930)/15/17/17.1 all exist and say what the
  design attributes to them - incl. 17.1's "So every P2-P4 change to QFN reaches the Mac in the same commit"
  (:1107-1108, quoted correctly at DESIGN:75-76), its pointer-tables and wired-limit rows, ARCH 15's "kernel parity vs
  host reference per variant" (:1027, quoted verbatim at DESIGN:216-217), and ARCH 17's last row ("GLM on Metal ...
  1.5 (P10)") that Q9 corrects ✓; ref/SPEC-saguaro.md carries MEM-1/2/6/7/9, PERF-9, CTX-1, LIFE-10/11 ✓ (LIFE-10 "VRAM
  part to host tier" and LIFE-11 "only once clean; unsaved ones written first" match the design's park-to-disk reading
  ✓); ref/DECISIONS.md carries D-001 :15, D-008 :22, D-013 :27, D-025 :39, D-041 :55 - every one matches the design's
  usage ✓; ref/PLAN-migration.md: P3-P7 headings with hours ✓, units "S = 1-2 h, M = 3-5.5 h, L = 8-9 h ... Rework
  factor x1.3 on the high end" :50-56 ✓ (DESIGN §6 quotes them exactly), P10 "19-30 h" :309 ✓, Mac gate round "3-5 h"
  :336 ✓, G1 :67 / G3 :69 / G4 :70 / GM :71 rows ✓, names.csv :256 + ARCH:456 ✓, the P3 item 13 refusal-texts deletion
  the design leans on ✓; the evictable rank order (1, 2, 3/6, 4, 5/7) matches P3 item 3 ✓; v1.3.11 is the plan's P0
  release line (:85) ✓.
- **Arithmetic**: the design's category totals are internally exact - (b) ~4,500 sums to 4,501 from the table's own
  section boundaries; (a) ~4,700 = 3,150+1,150+210+170; (c) ~530 = 390+60+25+56; P3 low 21 = 1+3+3+11+3; the grand
  total "~100-170" = 21-36+40-70+11-17+26-42+2-4 ✓; 7 gate rounds x 3-5 h = 21-35 ✓. The 99-ctest-target figure
  matches the int-p3d record (ctest 99/99 incl. pause_path_test, mem_worker_test) ✓.
- **Tests run: none** - the plan names no test module (its deliverables are the two documents, both present; there is no
  code for a test to exercise). tools/review_lint.py was run on this file after writing (OK, below). No GPU, no engine,
  no nvidia-smi; no build needed (nothing compiled).

## Findings

### N1 (nit) - the plan says the design is untracked; the coder committed it
PLAN-metal-unify-design.md:17: "DESIGN-metal-unify.md (untracked) + QUESTIONS-metal-unify.md". Commit 3fb9e0e62c adds
BOTH as tracked files. The deviation is toward more persistence than the plan asked for, not less: neither deliverable
is absent or weakened, and the house has committed such records before (REPORT-int-p3a/b/c/d.md; the int-p3d review's
N1 left the identical tracking question to the manager). Manager's call; no rework implied either way.

### N2 (nit) - approximate figures that differ from measurement at this HEAD (none load-bearing)
- DESIGN:20/:187/:420 "308 `missing(...)` entry points": measured 318 `missing(` call sites across the 10 stubs*.cpp
  (804 lines ✓), 299 distinct first-argument names. "~300" holds; 308 matches neither count.
- DESIGN:213 "Kernels (27 .metal, 6,320)" in the QM-only totals table: QM has 26 .metal files (kernels/ 23 +
  src/engine/msl/ 3); the 6,320-line figure is exact for those 26. The 27th is src/ik2/metal/kernels/ik2.metal, which
  §3.3 counts separately (1,561 ✓) - the row inherited the three-directory count.
- DESIGN:77-78 "~52 `SAGUARO_GPU_METAL` sites in G; ~160 across 31 shared files": measured 48 in generate.cpp; 138
  occurrences across 25 shared files (142 across 27 tree-wide incl. QM). The argument (the shared host is riddled with
  Metal workarounds) stands on 48 alone; the "~160/31" overstates.
- DESIGN:218 "the benches (alu, mm, rt, gridbar ~550)": measured 459 (39+116+238+66).
- DESIGN:216 "the 20 parity programs": 16 *parity*.cpp files (+ prompt_chain.cpp and 5 other test programs; all 8 names
  the design lists exist).
- DESIGN:32/:35 "~4.8K host lines (category a+c)" vs DESIGN:201-207's own (a) ~4,700 + (c) ~530 = ~5,230: the §0 table
  omits mac facts ~210, compat shim ~170, portability ~25, resource paths ~56 (461 lines). "~50 % of today's QFN Metal
  host code" holds either way (49 % / 54 %); QUESTIONS:18-19 repeats the 4.8K.
- DESIGN:401 "P4 ... 40-70 h": the P4 job table sums to 26 (low) - 43.5 (high), x1.3 = 56.6 - the stated range exceeds
  even the reworked sum (P3's 21 low is exact; P6/P7 sit within rounding of their sums). Estimates, not derivations;
  the plan requires a size per job, which the table has.

### N3 (nit) - line citations off by a few lines (every cited substance verified true)
- DESIGN:53/:355-356 "QM/CMakeLists.txt:117-136" and ":117-132 ... the 'B2' comment at :133-136": the list is set at
  :111 and appended (with the "REVIEW-RESULT B2" comment) at :126-129; :132 is the stubs comment, :135 add_library.
- DESIGN:374 "macos.yml:56-57: 'a virtual Mac's GPU does not'": the quote is at .github/workflows/macos.yml:61 (:56-57
  are the clang compile/run steps); the apple7 gating it describes is real (:62, :92-104).
- DESIGN:186 "setup_host.cpp:5" for "keep in step": the phrase is at engines/qfn/metal/src/engine/setup_host.cpp:2-4;
  :5 continues the sentence.
- DESIGN:175 "broker.hpp:107 grow": the grow declaration is at runtime/mem/include/saguaro/mem/broker.hpp:95 (:107 is
  inside its body); :179 external_pressure and :188 regrow are exact.
- QUESTIONS:138 quotes ARCH 17.1 as "QFN on Metal follows P2-P4 automatically" - a paraphrase in quotes; the actual
  text (ref/ARCH-saguaro.md:1107-1108) is "So every P2-P4 change to QFN reaches the Mac in the same commit", which
  DESIGN:75-76 quotes correctly.

### N4 (nit) - "the 28-function C seam" is 29
The table's enumeration (DESIGN:57-65) is exactly 28 functions, but the seam also has window_destroy (defined
engines/qfn/metal/src/engine/window.cpp:3672, called engines/qfn/src/core/verify.cpp:741), which the table omits. The
design's conclusion (the seam and its #if sites disappear) is unaffected.

### I1 (INFO) - references that do not resolve in this worktree (all disclosed in the docs themselves)
- logs/OVERNIGHT-20261218.md:91-96 and :121 (DESIGN:92, DESIGN:320) and logs/opencode-dev/plans/later/after-14-engine-
  tuning/PLAN.md:25-29 (DESIGN:99): no logs/ directory exists in this tree. The design says so itself ("Section 4 is
  therefore designed from its stated rules", DESIGN:98) and restates the three rules inline, so the design stands on
  its own text; the sources are unverifiable here.
- The quote "kept as set even above the cap (your choice)" (QUESTIONS:63-64, sourced to logs/:121): unverifiable here.
  The rule it describes IS in-tree: ref/DECISIONS.md:55 (D-041, Ken 12-17: nothing refuses at load; over-allocation =
  warning + red bar + banner) and ref/DECISIONS-ken-p3.md's CHANGE section (Ken 12-16: "It loads, warns, and FLAGS it").
- MU-2's deps "p3-broker-lib, evict_conversations" (DESIGN:395): not job names in ref/PLAN-migration.md (its P3 items
  2/3 are the Broker and Evictables jobs the deps evidently mean); they read as p3-breakdown ids, and that document
  (plans/arch-next/p3/P3-BREAKDOWN.md) is absent from this worktree - the same plan/tree-mismatch class the predecessor
  reviews recorded (their I6/I7).
- "The stock Qwen4 Mac configs set `SAGUARO_METAL_ARENA_GB` (a fixed 14.4 GB)" (QUESTIONS:60): no in-tree config sets
  it; the 14.4 GB figure matches the window.cpp:3347 comment ("the configured 14.4 GB arena") and
  config/env_reads_allow.txt:68/:913 confirm window.cpp and saguaro.py read the variable. The configs themselves live
  on the Mac side.

### I2 (INFO) - REPORT-metal-unify-design.md does not exist
The run brief names it; it is in neither the tree nor any commit (git log --all -- REPORT-metal-unify-design.md is
empty). The binding PLAN requires no report - its deliverables are DESIGN + QUESTIONS, both present - so under the
brief's own conformance rule (PLAN items only) this does not drive the verdict. The commit message (3fb9e0e62c) carries
the record. Whether to owe a committed report (the REPORT-int-p3a/b/c/d precedent) is the manager's call.

### I3 (INFO) - an untracked DECISIONS-ken-metal-unify.md arrived during this review
Untracked in the worktree (git status "??"; mtime 12-18 11:24, after the coder's 11:09 commit; absent at the run's
first git status). It is Ken's 12-18 answer to all nine questions: Q1 (a), Q2 yes, Q3 yes, Q4 yes, Q5 (a), Q6 keep
ggml-metal as a stopgap, Q7 (a), Q8 yes, Q9 yes - eight of nine exactly the design's recommendations. Q6 goes beyond
the design (QUESTIONS:95-104 recommends "keep ggml-metal for 1.4; consider MSL only if a Mac G3 shows a gap"; Ken adds:
no llama.cpp pin at all after 1.4, replaced piece by piece gated on parity + speed; IN 1.4 the kernel registry must
treat every ggml kernel as a replaceable entry with no baked-in calls; sizing job pin-free-inventory). The design
document is complete and consistent with Ken's answers; nothing in it needs rewriting for them. The manager should
fold Ken's Q6 additions into the Q9 plan edits (DESIGN:446-449) when the MU jobs are slotted, and note that
DECISIONS-ken-metal-unify.md is itself untracked (N1's question applies to it too).

### I4 (INFO) - ARCH 17.1's "src/metal 24,419 lines" is stale; the design's number is the tree's truth
ref/ARCH-saguaro.md:1121-1122 says 24,419; the tree measures 5,042 (19 files, exact; DESIGN:221 is right). Relevant
when Q9's ARCH corrections land.

## Plan conformance

| # | PLAN-metal-unify-design.md item | Status | Evidence |
|---|---|---|---|
| 1 | Inventory engines/qfn/metal - for each host file what it does, which shared component already does the same, and (a) backend / (b) delete / (c) Metal-only + where it lives; same for src/metal and src/ik2/metal | done (3fb9e0e62c) | DESIGN §3.1-3.3: all 19 src/metal files and all QM/ik2 host files dispositioned with evidence; every line total exact (9,719 / 5,042 / 5,518); the plan's counts (62/17/11/1/27) are the three-directory sums and reconcile exactly; the five tools/*.py dev scripts other than gen_stubs.py carry no disposition (outside the plan's counted C-family scope) |
| 2 | The Mac arena/K/V give-way + regrow + macOS pressure expressed in the 1.4 mem::/claims/give-way design, not as Metal code | done (3fb9e0e62c) | DESIGN §4: capacity on planner.hpp:18, the footprint-cap FreeBytesFn rule, Ledger owner tags, the MEM-7 evictable ranks with park-to-disk at 3/6, Broker::grow/regrow/external_pressure mapping, the hysteresis as sampler config, 4 L1 cases on gpu::fake-unified; the reference branch's rules taken from its stated rules (DESIGN:98-104 discloses the branch is not in the repo; I1) and MU-2 fetches it first |
| 3 | The build: one CMake project with a Metal backend option (no separate QM CMake project); the same tests on Metal (gpu::fake + the L1 scenarios); CI on apple7+ | done (3fb9e0e62c), the apple7+ CI shape answered with the verified constraint and routed to Ken via Q5 | DESIGN §5: SAGUARO_BACKEND=metal replacing MAYA_ENABLE_METAL + return() (CMakeLists.txt:113-117 ✓), QM/CMakeLists.txt + the two side projects replaced, L0/L1 (99 targets) on macOS unchanged, gpu-metal label, saguaro.py on the one configure. Hosted runners lack Apple7 (macos.yml:61 ✓), so hosted CI = build + CPU suites and parity runs on the Mac gate; Ken approved exactly that shape (DECISIONS-ken-metal-unify.md:20-22) |
| 4 | A migration plan in the PLAN-migration.md format: phases slotted into P3-P7 (not a separate P10), each job with deps, size in hours, the card checks on the Mac, and what gets deleted when; say what is unknowable without a Mac | done (3fb9e0e62c) | DESIGN §6: MU-1..MU-14 in P3/P4/P6/P7 (+ the P5 note), per-job Deps/Size/Card-check/Deleted columns, units quoted exactly from PLAN-migration:50-56, P10 deleted with the ARCH 17/17.1/R9 edits listed, per-phase exit criteria, Mac card-hours 21-35 from the plan's own 3-5 h figure; §8 lists the 11 Mac-only measurements (8.1-8.11) |
| 5 | Deliverable: DESIGN-metal-unify.md | done (3fb9e0e62c; tracked although the plan says untracked - N1, manager's call) | 501 lines; every cited file:line re-verified at this HEAD above |
| 6 | Deliverable: QUESTIONS-metal-unify.md for Ken's decisions, each with a recommendation | done (3fb9e0e62c) | 9 questions, each with an explicit recommendation; Ken answered all nine (DECISIONS-ken-metal-unify.md, I3), eight exactly as recommended, Q6 extended beyond the design |

No PLAN-UPDATE or RCA is named by the plan or present in the tree; no plan item is unkept, and nothing the coder owed
was passed over. The one judgment call (item 3's "CI on apple7+") is not an unkept item: the design specifies the CI
shape, states the verified reason hosted CI cannot carry Apple7 parity, and puts the decision to Ken with a
recommendation - the mechanism the plan itself provides (deliverable 2) - and Ken has since signed that recommendation.
No test changed state (the diff contains no tests), no assertion was weakened (none exists), the generated file
serve/qfn_engine.py is untouched, and behaviour with any feature off is byte-identical by construction (no code).

Rules checked: VER-6 (the review's own format; ref/SPEC-saguaro.md; tools/review_lint.py). No SPEC rule id is touched
by code - the diff is design-only, no runtime behaviour exists to check against one. The design's rule citations were
verified to resolve as the design uses them: MEM-1/2/6/7/9, PERF-9, CTX-1, LIFE-10/11, D-001/D-008/D-013/D-025/D-041,
S-22, R9, ARCH 2.1-2.4/3/3.1/5.5/5.7/14/15/17/17.1. (The brief names plans/arch-next/SPEC-saguaro.md; that path is
absent from this worktree - SPEC/ARCH/PLAN-migration/DECISIONS live under ref/, the same plan/tree mismatch the
predecessor reviews recorded.)

## GPU work owed to the manager

None from this diff: it changes no code, runs no test, and the plan names no test module. For the record (future work
of the MU jobs, not owed by this review or the coder's run): DESIGN §6's per-job "Card check" column (MU-1..MU-14) and
§8's 11 Mac-only measurements (8.1-8.11) - incl. 8.5's regrow baseline on v1.3.11 and on saguaro/q1-mac-arena-fill,
8.8's macos-14 Apple7 probe, and the 3-5 h Mac gate rounds per phase.

## Run compliance

Read-only except this file: no code, plan, report, design or doc edited; nothing committed but REVIEW-RESULT.md
(named-path add). No GPU, no engine, no nvidia-smi; no test modules run (the plan names none); no build (nothing to
build). Relative paths only; worktree-contained; no cd, no cd .., no git stash, no pkill -f/pgrep -f; no sub-agents;
no questions asked; no attribution trailers in this review or in the reviewed commit 3fb9e0e62c (checked).