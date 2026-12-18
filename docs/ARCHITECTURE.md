# ARCHITECTURE - the design in one place, for contributors

This page is the map of how Saguaro is put together: which process does what, which unit owns which job, where a new
kernel / tuning row / model family goes, and which rules and tests hold the pieces in place. It is written for someone
sending a pull request, not for a buyer.

Three rules govern this page:

- **Every claim about the code names the file.** If a sentence describes behaviour, the file (and where useful the
  line) that carries it is named. A claim that cannot be named does not belong here.
- **Shipped and in-progress are marked apart.** The tree is 1.3.10 (VERSION) with the 1.4 migration landing beside it
  (CHANGELOG.md's "Saguaro 1.4 beta (unreleased)" section). A designed piece that is not built yet is described as
  designed, never as existing. Markers used below: **[shipped]** (live in 1.3.10 and earlier), **[1.4 in progress]**
  (built in this tree, not yet live or not yet complete), **[designed]** (spec and plan exist; nothing in the tree).
- **The reference docs are not copied here.** The full settings list lives in [SETTINGS.md](SETTINGS.md) and
  [SETTINGS-TOML.md](SETTINGS-TOML.md); the tuning path in [TUNING.md](TUNING.md); the release procedure in
  [RELEASE-CHECKS.md](RELEASE-CHECKS.md); the message schema in [WIRE.md](WIRE.md); the new-engine checklist in
  [NEW-MODEL-CHECKLIST.md](NEW-MODEL-CHECKLIST.md). This page links them and says only what a contributor needs to
  find their way.

The design itself is written up in `ref/` (ARCH-saguaro.md, SPEC-saguaro.md, DECISIONS.md, PLAN-migration.md - the
round-4 documents this tree's migration follows). Where this page states the design rather than the code, it cites
those. The rule traceability lives in `spec.lock` and `tools/spec/trace.py` (section 8).

---

## 1. The process layout

### 1.1 One server process, one engine process per loaded model [shipped]

The server (`serve/server.py`, ~13,200 lines) is one Python process: HTTP, the OpenAI-compatible API, the web UI,
auth, the queue, `/metrics`, the admin surface. Each loaded model runs as a separate engine **process**, spawned by
the server and driven over a private pipe pair: `serve/server.py:1854` spawns the engine with
`subprocess.Popen([exe, "--serve", *args], stdin=PIPE, stdout=PIPE, stderr=<log>)`. The engine's stdout carries the
protocol; its stderr goes to the engine log.

The reasons the design gives for one process per model (ref/ARCH-saguaro.md section 1) are the reasons visible in the
tree today: a device fault needs a process exit, the OOM killer and Windows job objects act on processes, a model
switch is a process start/stop, per-family binaries keep kernel sets small, and pipes behave the same on Linux, macOS
and Windows. An in-process API was rejected (one CUDA context per Python process, GIL, fault isolation - ref/ARCH
section 1; the layering lint `tools/lint/layering.py` encodes the same direction: serve/ imports nothing outside
itself).

### 1.2 The pipe carries a text protocol today [shipped]

The engine writes protocol lines on stdout; the driver parses them. There are two driver kinds, chosen by
`engine_kind()` (`serve/server.py:32-45`):

- **"batch"** - the QFN engines (`saguaro-qfn`, which serves both Qwen3.8-Flash-Next and Qwen4): the driver is
  `serve/qfn_engine.py` (~4,700 lines), speaking QFN's batch protocol (BGEN / BDONE / BSTOP, slot admission on the
  server side, session files, the vision encoder). `serve/qfn_engine.py:1-3` declares the file the source of its
  driver (the old generate-from-engine route is gone in this tree).
- **"line"** - every other engine (the `maya` GLM engine, `saguaro-ik2`, `saguaro-hy4`, `saguaro-ling`, and the rest):
  the one-token-at-a-time GEN/DONE line protocol, one request at a time (`serve/server.py:33-38`).

The engine side of the batch protocol is written in `engines/qfn/src/program/generate.cpp` (~31,400 lines; `main()`
and its lambdas - the planned split is section 3). Protocol and error lines share stdout today; the wire design moves
logs to stderr and frames the protocol (section 1.3).

### 1.3 Wire 3: the framed protocol is built, not wired [1.4 in progress]

The target protocol - "wire 3" (ref/ARCH-saguaro.md section 1, D-006) - is fully specified and its machinery is in
the tree, but **nothing runs on it yet**:

- `wire/schema.toml` (1,081 lines, proto 3) is the one source of every engine<->server message: 46 messages, a binary
  TOKEN frame format (`u32 length | u8 kind | header | payload`, no JSON on the hot path), stable kind ids.
- `tools/wire/gen.py` generates the codecs from the schema: `runtime/wire/wire_gen.{hpp,cpp}` (C++),
  `serve/wire/wire_gen.py` (Python) and `docs/WIRE.md`. The generated files carry a "GENERATED - do not edit" header
  and `gen.py --check` fails CI while they differ from the schema.
- `tools/wire/fuzz_decode.py` and `tools/wire/record_replay.py` are the decoder fuzz and the recorded-session replay
  (the wire's two test obligations, ref/ARCH section 1).
- The schema's own header says it plainly: "Nothing switches to the wire yet: the interim text protocol (ARCH 1.2,
  serve/qfn_engine.py's line parser and the engine's protocol_out writers) stays in charge until P5 wires these codecs
  in (item 3: EngineClient)." Same statement in `docs/WIRE.md`.

The interim line protocol is therefore what a contributor will see in the live code: text lines, positional parsing,
errors on stdout. Wire 3 arrives with P5 (ref/PLAN-migration.md), which also brings ranks end to end (section 4.3)
and deletes the server's slot choice.

### 1.4 The startup handshake: built, not called [1.4 in progress]

The two-stage handshake (hello / hello_ack, D-006) exists as libraries on both sides - `serve/wire/handshake.py` and
`runtime/wire/handshake.{hpp,cpp}` - and refuses a proto or schema_hash mismatch with one line carrying both values
(ERR-12). Neither the live engine nor the live server calls them yet; they land with P5's EngineClient. The design
note is `docs/design/arch14/D-handshake.md`: there is no version check today.

---

## 2. The server (serve/)

`serve/server.py` is today's monolith: HTTP routes, the request turn (loop guard, tool repair, think budget, retry),
templates and tokenization, the queue, metrics, admin, the vision towers' lifecycle, the conversation UI. The planned
split into serve/http, serve/families/<x>.py, serve/generate.py, serve/driver/, serve/queue.py, serve/metrics.py,
serve/conv_ui.py, serve/admin.py, serve/vision/, serve/auth.py is ref/ARCH-saguaro.md section 16 (P11); it has not
happened - server.py is still one file.

The 1.4 pieces that have landed are separate modules the monolith imports:

- `serve/errors.py` **[1.4 in progress]** - the one error contract: the closed ERR-1..ERR-13 kind set (SPEC's ERR
  table) and one envelope on every error answer; `gpu_busy` (ERR-8) is gone - a busy card means a wait with
  heartbeats, never a refusal. `tools/lint/err_lint.py` walks the raise/return sites against the closed set.
- `serve/mem_ledger.py` **[1.4 in progress]** - parses the engine's `INFO mem=` report (one line, `owner@device:bytes`
  rows) and puts the ledger's per-owner bytes on `/metrics` and in the load table (`serve/server.py:6700, 6837,
  12418`). An engine that says nothing yields nothing: the section is dormant until the engine reports (section 4.1).
- `serve/expert_counters.py` **[1.4 in progress]** - the monotonic per-rank expert-counter ledger (hits, misses,
  bytes moved, ranks 0-9) behind `/metrics`' `expert_ranks` / `expert_totals` (SCHED-7, P5 item 8). Every request
  counts under rank 5 today because no request carries a rank yet; the counters are the seed for the residency
  weighting decision (D-022, amended by S-7/D-039).
- `serve/img1.py` + `serve/preprocess.py` **[1.4 in progress]** - IMG1, the one picture ABI (count, then per picture
  its position, w, h and RGB888 pixels), and the one Python preprocessor base with the Qwen4 family as its first
  subclass. The towers still speak their own formats (ENC lines for vision-qfn/vision-glm, DSI1/MMI1 for ds4/mm3/hy4,
  PPM for ling); each switches to IMG1 in its own P7 port. `serve/test_img1.py` and `serve/test_preprocess.py` pin
  the format and the byte-identity against the old Qwen4 path.
- `serve/wire/` and `serve/fake_*_engine.py` - the wire codecs/handshake (section 1.3) and the mock engines the
  server's own tests run against.

Auth today is the server's own key checks plus FairLock's priority classes; the Principal design (rank ceiling, max
wait, ref/ARCH section 12/AUTH) is planned with P5 and has not landed.

---

## 3. The engines

Engines are per-family C++ binaries, built by the one top-level CMake project (the top `CMakeLists.txt` defines the
targets: `maya` for GLM-5.3-Flash at CMakeLists.txt:995, `maya-ds4` :1012, `maya-mm3` :1248, `maya-hy4` :1268,
`saguaro-ik2` :1548, `saguaro-ling` :1755; the QFN engine is configured through the top project as `saguaro-qfn`,
CMakeLists.txt:2768-2868, from `engines/qfn/CMakeLists.txt`'s `strata` target at engines/qfn/CMakeLists.txt:1266).
The vision tower for QFN is its own binary, `vision-qfn` (engines/qfn/tools/vision/CMakeLists.txt:146-153).

The QFN engine's logic still lives in `engines/qfn/src/program/generate.cpp` - `main()`, its lambdas and its
~320 getenv reads. The 1.4 rule for new code is the one that matters to a contributor: **new runtime code lands as a
library with its own unit tests, called from today's `main()`, never written into `main()`'s lambdas**
(ref/PLAN-migration.md "Rules for every phase"; ref/ARCH-saguaro.md section 0). That is how the pieces below got
built: the memory ledger, the planner, the wire codecs are libraries under `runtime/` and `src/`, and the engine's
`main()` calls them. The split of `main()` into sched/conv/spec/sample units is P4 (ref/PLAN-migration.md); until it
lands, generate.cpp stays as it is.

Every engine target carries a **build stamp** [shipped, 1.3.10]: one hash of everything the target is built from
(sources, headers, included .cu, CMake files, compile options, toolkit version - `tools/build_stamp.py`), compiled
in, printed on the first load line, written to `build/<target>.stamp`, and `--update` rebuilds an engine whose stamp
is not the tree's (top CMakeLists.txt:25-33; CHANGELOG.md's 1.3.10 section). Card numbers come only from clean build
dirs whose stamp matches (PERF-8, D-028; the gate's GS check, section 8).

The model-family plug-in interface the design describes - `models/<family>/` declaring a ModelSpec, the runtime
planning/allocating/scheduling/saving (ref/ARCH-saguaro.md section 3) - is **[designed]**, not built. Today a family
is a binary plus a driver plus its own code; section 6 says where a new family goes in the meantime.

---

## 4. The runtime units

The units below are the target architecture's names (ref/ARCH-saguaro.md). For each: what is in the tree now, and
what is designed for later.

### 4.1 Memory: the ledger, the planner, the give-way order

**The ledger** [1.4 in progress] is `runtime/mem/` - one library that makes every device, pinned-host, VMM and
engine-owned host allocation, each with an owner tag: `runtime/mem/include/saguaro/mem/ledger.hpp`,
`types.hpp` (the owner tags: weights, kv, experts, vision, scratch, blas_ws, graph_pool, comm, driver,
pinned_staging, other), `platform_use.hpp`, `reconcile.hpp` (the per-platform foreign-use sources),
`load_overheads.hpp` (the named fixed overheads measured at load), `backend.hpp` +
`runtime/mem/src/backend_cuda.cpp`. Its tests
are `runtime/mem/tests/` (ledger_test, overheads_test, reconcile_test, binding_test, binding_selftest_fake_test),
built as CPU test targets (top CMakeLists.txt:309-330).

The QFN engine's allocations are routed through it: `engines/qfn/include/strata/core/mem_route.hpp` wraps the raw
calls with ledger records (the P2 route-allocs pass; the raw-allocation lint `tools/lint/raw_alloc.py` with its
expiring allowlist `tools/lint/raw_alloc_allow.txt` keeps the wrap honest). The engine reports the ledger as one
`INFO mem=` line; `serve/mem_ledger.py` puts it on `/metrics` and in the load table (section 2). What is **not**
built: the planner in force at load, claims, the broker, and the reconcile gate's production run - `spec.lock` carries
the ledger rules (MEM-1..MEM-4, MEM-10) as `pending: P2` and the claims/broker rules (MEM-5, MEM-6, MEM-8) as
`pending: P3`, while MEM-7, MEM-9 and MEM-12 are pinned to the shipped tests below.

**The planner** [1.4 in progress, library only] is `runtime/mem/include/saguaro/mem/planner.hpp` with
`runtime/mem/src/plan_main.cpp` (the `--plan` entry). It computes whether a config's guarantee physically exists in
the box's VRAM + RAM (CTX-3/CTX-3a, per NUMA node and memory kind, TTM and Metal limits). It is not in force at load
yet: docs/SETTINGS-TOML.md's over-allocation section says so - "The planner is not in the current build yet; the stop
is owed when it lands." Today over-allocation is a **warning**, never a silent refusal (docs/SETTINGS-TOML.md; the
start's "RAM is tight" line; the config self-check `tools/settings_schema.py`).

**Force.** `config/settings.toml:80` carries the `force_config` key (rule CTX-7, config-file only, never env). No
runtime code acts on it yet; the release gate refuses a config that carries it (docs/SETTINGS-TOML.md). Note for
contributors: ref/DECISIONS.md's D-041 (2026-12-17, after this tree's base) rules that there is **no** force_config
setting - over-allocation stays a warning with the red context bar and banner, a failed dedicated pin continues shared
with a loud line - superseding the force half of D-019/D-020. The tree has not caught up with D-041; when it does,
this key and its docs go.

**The give-way order** is split in two. What is shipped [shipped, 1.3.10] is QFN's own give-way machinery, pinned by
tests: `engines/qfn/src/core/giveback_policy_test.cpp` (MEM-7's order - idle/parked conversations give way before a
running one pauses), `engines/qfn/src/core/vram_giveway_test.cpp` (MEM-9, foreign pressure: the expert cache gives
way, a request waits and is answered), `engines/qfn/tests/program/loan_room_test.cpp` (MEM-12, the vision loan's
room). These carry the 1.3.10 fix that removed the request-time memory refusal (CHANGELOG.md's 1.3.10 section: "a
request that needs room now waits while the expert cache gives way and is then answered"). What is built but not
live [1.4 in progress] is the **compiled** give-way table as a constant:
`include/saguaro/config/tuning_table_generated.hpp:96`'s `kGiveWayOrder` (the nine ranks of MEM-7, generated by
`tools/gen_tuning_table.py`, pinned by `tools/test_gen_tuning_table.py`). Nothing reads it yet; P3's broker consumes
it (ref/ARCH-saguaro.md section 5.3). The recency window that splits ranks 3/6 is `recent_s = 120.0` in every family's
tuning file (`tuning/qfn.toml`'s `[policy]`), DS4's elastic hold folded in (D-027); the measured agent-gap p90 that
will set it is P0's `tools/measure/agent_gaps.py` job - the tool is in the tree, its report is not.

### 4.2 Binding: how a row's memory is attached [1.4 in progress]

A conversation's state chunks are attached to a fixed per-row VA window two ways: remap (VMM map/unmap) or pointer
tables. The choice is made at load by a probe: `runtime/mem/include/saguaro/mem/binding.hpp` (`choose()`, ARCH 5.5's
three conditions), the shared self-test `binding_selftest_core.hpp` (the 10-iteration map/write/read-back/checksum/
unmap loop), and the engine's per-device probe line at `engines/qfn/src/program/generate.cpp:8642`
(`saguaro::mem::binding_probe`). The compiled per-backend verdict table is all-Unknown until the P2.5 card runs land
(`REPORT-vmm-remap.md` does not exist in this tree; the bench that produces it,
`tools/bench/vmm_remap_bench.cu`, is in the tree and adopts the shared self-test core). Tests:
`runtime/mem/tests/binding_test.cpp` (the choice corners), `binding_selftest_fake_test.cpp` (on `gpu::fake`).

### 4.3 Scheduling and ranks [designed; one piece shipped]

Today the server picks the slot: `serve/qfn_engine.py`'s `pick_slot` (serve/qfn_engine.py:2985) routes a
prompt to the slot whose held conversation it can extend, and the engine admits or refuses on memory. The design moves
placement to the engine (D-003, SCHED-3) with P5; `pick_slot` and its tests are then deleted.

**Ranks 0-9** (SCHED-4) replace high/normal/low: the principal sets the ceiling, a client may ask lower
(`X-Saguaro-Rank`), aging raises the effective rank for admission only, displacement compares base ranks, rank 0 is
idle time only (ref/ARCH-saguaro.md section 7; D-004, D-018, D-032). **Nothing of this is live yet**: no request
carries a rank, so `serve/expert_counters.py` counts everything under rank 5 (section 2). What is built is the
counter side (P5 item 8) and the policy constants in the compiled table (rank weights, `age_step_s`, in
`include/saguaro/config/tuning_table_generated.hpp`, generated from the tuning files). The equal-rank deadlock break
(SCHED-9a, D-030) and the 30 s anti-thrash grace are P3 work.

### 4.4 Conversations [shipped per engine; the store is designed]

A conversation is one chat's history plus the model state derived from it. What is shipped is QFN's machinery:
session files (`engines/qfn/src/core/conversation_file.cpp`), the park policy (`engines/qfn/src/core/park_policy*`,
pinned by `park_policy_test.cpp` / `park_release_test.cpp` for LIFE-10/11), the session cap with cross-model LRU
(`tests/session_cap_test.cpp`, LIFE-12/PERS-3), the exit save (`tests/exit_save_test.cpp`, LIFE-15/PERS-4), the
restore path (`tests/restore_test.cpp`, PERS-1), and prefix reuse on admit
(`engines/qfn/src/program/admit_reuse_test.cpp`, LIFE-I5 - the engine matches the longest saved prefix in the same
mode). The device-fault path exits and the server restarts with backoff
(`engines/qfn/tests/core/device_error_test.cpp`, LIFE-16).

What is designed [designed]: one conversation store with the lifecycle FSM (QUEUED/RESTORING/READING/YIELDED/
DECODING/PAUSED/IDLE/PARKED/SAVED/DROPPED, SPEC's LIFE table), the PrefixIndex as continuation identity, and the
claims that make admission a bookkeeping act (MEM-6, P3). The states and transitions are pinned rule by rule in
`spec.lock`; most are `pending: P3`.

### 4.5 Drafting [shipped per engine; one controller is designed]

QFN's drafting lives in `engines/qfn/src/spec/` (the controller - width per conversation per step, the load gate -
and the suffix/lookup drafters) with the MTP/DFlash heads beside the model (`engines/qfn/src/core/dflash2*.cpp`,
`dmtp.cpp`). The design (ref/ARCH-saguaro.md section 8) keeps the controller as-is and generalises the drafter
interface (`spec::Drafter`, model-provided MTP/DSpark/DFlash plus runtime-provided lookup/suffix); the exactness rule
is DRAFT-1: every drafted token follows the target's own chain exactly, by exact match or rejection sampling chosen
by temperature from the tuning tables - no user switch. The statistical test (chi-square over temperatures, both
methods) is a P6 obligation.

### 4.6 Sampling [shipped per engine; one sampler is designed]

QFN samples on the device: `engines/qfn/src/kernels/cuda/sampler.cu` writes into the process's one logits buffer,
verify is host-side over device results (`engines/qfn/src/core/verify.cpp`). The design (ref/ARCH-saguaro.md sections
3.1, 8) replaces the eight-plus samplers with one `sample::Sampler` over a runtime-owned `LogitsWindow`
(P8, [designed]), and adds the counter RNG keyed (seed, request, position) so a paused/resumed request draws the same
numbers (DET-4; the `sampling.seed` setting in `config/settings.toml` names the rule).

### 4.7 Artifacts and packs [shipped: five readers; one reader is designed]

Weights arrive as packs, and today five readers exist: `src/strata_fmt/strata_pack.{hpp,cpp}` (Strata .strata, used by
Inkling and Hy4 SQ), `src/hy4/hy4_pack.hpp` (HYE1), `src/ds4/ds4_packinfo.cpp` (DSE1), `src/mm3/mm3_pack.hpp`, and
`engines/qfn/src/core/expert_source.cpp` (QFN's pack + direct-I/O expert reads); IK2 and Ling read GGUF directly.
The design (ref/ARCH-saguaro.md section 11) is one `artifact::Source` interface with per-container adapters and a new
SGPK v1 container for new packs - no forced repack in 1.4 (S-21) [designed]. Pictures are separate: IMG1 (section 2)
is the one picture ABI the towers will read; the vision towers' peaks are planned owners in the planner's `must(d)`
(MEM-13, D-031) once the planner is in force.

### 4.8 exec and Comm: parallelism [shipped per engine; one plan is designed]

Every parallel mode has its own device logic today: QFN's layer split + split ring
(`engines/qfn/include/strata/program/split_ring.hpp`), DS4's expert-parallel pairs (`src/ds4/`, `SAGUARO_DS4_EP`),
MM3's tensor parallel (`src/mm3/mm3_tp.cu`),
IK2's `--tp`, Qwen4's EP across the four T4s. The design (ref/ARCH-saguaro.md section 6) is one `exec::Plan`
(`choose()` over the ModelSpec + topology, pure and property-tested) and one `Comm` interface (NCCL/RCCL, peer, host
bounce) - P9 [designed]. Each engine's own collectives are replaced only where its speed gate (G3) says no slower.

---

## 5. What is shared and what is per-family

**Shared (one copy, every family):**

- the server (`serve/server.py` + the serve/ modules of section 2);
- the runtime libraries: `runtime/mem/` (ledger, planner, reconcile, binding), `runtime/wire/` (codecs, handshake);
- the config and tuning machinery: `config/settings.toml`, `tools/settings_schema.py`, `tools/gen_settings_doc.py`,
  `tools/gen_tuning_table.py`, `tools/calibrate_driver/`;
- the fakes used by the CPU tests: `src/gpu/fake/gpu_fake.{hpp,cpp}` (the C++ fake GPU) and
  `models/fake/saguaro_fake.py` (the `saguaro-fake` engine stand-in, PLAN-p1-gpu-fake);
- the toolchain: the top CMake project, `tools/build_stamp.py`, `tools/gate/`, `tools/spec/`, `tools/lint/`.

**Per family:**

- the engine binary and its code (`engines/qfn/` for QFN/Qwen4; `src/ds4/`, `src/mm3/`, `src/hy4/`, `src/ik2/`,
  `src/ling/`, and `src/` itself for the `maya` GLM engine - section 3's target list);
- the driver where one differs (QFN's batch driver `serve/qfn_engine.py`; the line protocol is shared);
- the family files the server imports for templates and tokenization (`serve/qwen4_encoding.py`,
  `serve/ds41_encoding.py`, `serve/ernie55_encoding.py`, `serve/glm5_chat_template.jinja`, and the vision prep
  `serve/ds4_vision.py`, `serve/hy4_vision.py`, `serve/mm3_vision.py` - the future serve/families/<x>.py of
  ref/ARCH section 16);
- the tuning table `tuning/<family>.toml` (seven files: qfn, ds4, glm, hy4, ik2, ling, mm3);
- its session/pack formats today (section 4.7), until the artifact adapters land.

The class tree inside the tuning files is hardware, not family: it is byte-identical in all seven files and pinned so
(`tools/test_tuning_tomls.py` checks all seven against each other and against the generator's data).

---

## 6. Where a new kernel / a new card's tuning row / a new model family goes

**A new kernel.** Kernel sources live with their engine: `engines/qfn/src/kernels/` (cuda/, cpu/ beside the parity
tests - the pattern there is one kernel source, a `*_parity.cpp`/`*_test.cpp` host reference beside it, and the
arch-gated variants). Rules that bind a new kernel in this tree:

- never `#include` a `.cu`/`.cpp` source file - `tools/lint/no_include_source.py` fails it (BLD-4; the per-model
  variants of today are the expiring allowlist's exception, replaced by `saguaro_kernel_variants()` compile
  definitions in P1's follow-up);
- every device intrinsic below an arch guard - `engines/qfn/tools/check_isa_guard.py` and
  `tools/check_pre75.py` keep sm_70+ intrinsics out of the Pascal build;
- allocations go through the ledger's route wrappers, not raw calls - `tools/lint/raw_alloc.py`;
- nothing prints to stdout in engine runtime code - `tools/lint/stdout_lint.py` (the protocol owns stdout);
- the kernel's tuning values belong in the family's `tuning/<family>.toml` row (section 7), cited by a `source` line.

The kernel registry that picks a variant by declared capabilities (ref/ARCH section 4.1, CFG-4/5) is P6 item 3
[designed]; until then the engine's own dispatch (arch tables, `engines/qfn/src/core/arch_defaults.cpp` and friends)
chooses, and a new variant's values still go through the tuning table.

**A new card's tuning row.** Two places, depending on who tunes:

- the **compiled table** (everyone): add a `[[row]]` to `tuning/<family>.toml` keyed by (arch or class, family,
  quant, topology class), cite the C++ lines its values moved from in the row's `source` field, then run
  `python3 tools/gen_tuning_table.py` (writes `include/saguaro/config/tuning_table_generated.hpp`; `--check` verifies)
  and keep `tools/test_tuning_tomls.py` green - it pins every row's values against the cited sources and the class
  tree against the other six files. A class may cut a field from its parent (`tuning_cut`), and capabilities are
  declared per class, never inherited (CFG-5 - see the class tree's comment block in `tuning/qfn.toml`).
- the **machine profile** (one box): `tools/calibrate_driver.py <family> <config.json>` measures short sweeps on the
  user's card and writes `var/tuning/<device-key>.toml` (CFG-6) with the guardrails - exact choices only, never
  lossy, evidence per entry, validity keyed on the tuning ABI and driver major; `tools/calibrate_driver.py check
  <profile.toml>` re-checks a profile. Promotion into the compiled table is a manual, reviewed edit (D-024).

**A new model family.** Today a family is an engine binary plus a driver plus config; the procedure is
[NEW-MODEL-CHECKLIST.md](NEW-MODEL-CHECKLIST.md) - the load-based parity gate first, then prompt reads,
conversations, multi-GPU, drafting, server/setup/tooling, rollout - and [FEATURES.md](FEATURES.md) is the feature
matrix a new engine is checked against row by row. The moving parts: a new `add_executable` in the top CMake project
(section 3's list is the pattern), a driver kind in `serve/server.py`'s `engine_kind()` if the protocol differs
(section 1.2), a `tuning/<family>.toml` (copy the class tree - the seven are pinned identical - and fill the family's
rows), and a `config/settings.toml` key for every user-facing knob it reads (section 7). The C++ plug-in interface
that would make a family a declaration instead of a binary (`models/<family>/register.cpp`, ref/ARCH section 3) is
P7+ [designed]; ERNIE is the design's example of a second family sharing a first's layers rather than an `is_ernie`
branch.

---

## 7. Settings and tuning tables: the rules and the tests that enforce them

The configuration model (ref/ARCH-saguaro.md section 4, D-005) has one rule a contributor feels immediately:
**one name, one doc row, a test that enforces both.**

**User settings.** `config/settings.toml` is the schema - 79 `[settings.*]` entries, every user-facing knob the server
and setup take, each with type, default, range, the spec rule it serves (`rule`), a one-line doc, and the old flag or
config key it replaces (`replaces`). The rules:

- a new setting goes in this file, never to env - every seeded key is `env = false`, and `tools/check_env_ban.py`
  fails a `getenv`/`environ` read outside the settings code (its allowlist is `config/env_reads_allow.txt`; the
  engine-side twin is `tools/test_engine_env_names.py`, a lint-by-design over every engine source, D-040);
- an unknown or invalid key in a config's `"settings"` block stops the load (CFG-1/ERR-12); today the enforcement
  point is the self-check `python3 tools/settings_schema.py <config.json>` - the load-time stop lands with P3
  (docs/SETTINGS-TOML.md says so);
- the docs table is generated: `docs/SETTINGS.md`'s table comes from the schema via `tools/gen_settings_doc.py`, and
  `--check` fails CI while the page differs from what the schema gives; `tools/test_settings_doc.py` fails while any
  `SAGUARO_*`/`MAYA_*`/`STRATA_*` name serve/ or saguaro.py reads is missing from the page, and `tools/test_tuning_doc.py`
  fails while [TUNING.md](TUNING.md) names a switch the code does not read;
- overrides (registered, expiring, printed) and the classification of the ~2,424 legacy env names are P6's
  `names.csv` job - not merged in this tree (ref/PLAN-migration.md P6 item 5);
- the repeatable-switches scan `tools/test_repeatable_switches.py` keeps every switch classified (lint-by-design,
  D-040).

The user-facing pages are [SETTINGS.md](SETTINGS.md) (the full reference) and
[SETTINGS-TOML.md](SETTINGS-TOML.md) (the schema's contract: where the file lives, precedence, the over-allocation
warning). This page does not restate them.

**Tuning tables.** `tuning/<family>.toml` (seven files) is the source; `tools/gen_tuning_table.py` generates
`include/saguaro/config/tuning_table_generated.hpp` (the compiled `struct Tuning`: policy constants - `answer_reserve`
32768 cells per family, `recent_s`, the rank weights, the give-way order - plus the class tree and the per-family
default rows). The generated header carries a "do not edit" line; `--check` and `tools/test_gen_tuning_table.py`
(en)force it, the give-way order included. The class tree (CFG-5) is identical in all seven files and pinned
(`tools/test_tuning_tomls.py`); `tools/test_cfg7_completeness.py` resolves every class's representative arch to a
complete, valid row (CFG-7); `tools/tuning_schema.py` is the schema's reader. **Nothing reads the generated table yet**
- the engines still take their values from the env/config names the rows cite; P3's resolver and P6's kernel registry
consume it (`tuning/qfn.toml`'s header says so). Resolution order when it lands: override > machine profile > exact
arch row > class > parent > backend generic > generic (CFG-4), with capabilities declared per class and never
inherited (CFG-5).

---

## 8. The release gate

The procedure is [RELEASE-CHECKS.md](RELEASE-CHECKS.md) - every release is a prerelease first, deployed with the
stock commands onto the test hosts before it ships; the golden answers, the nightly run and the long-context step
live there and in `tools/release_gate.py`. What this page adds is the machinery that checks a change is *measurable
at all*:

- **One gate entry, every gate** [1.4 in progress]: `tools/gate/run.py --gate <G> --host <h> --config <cfg>` knows
  GS, G0-G4 and GM (tools/gate/run.py:68), built on `tools/card_tests/cardrun.py`. GS - the stamp gate - runs before
  any measurement: the clean-build marker (`build/<engine>.clean`, holding the tree stamp) and the stamp itself must
  match the checked-out tree (PERF-8, D-028, BLD-2/3); a config with `force_config` or Turbo on is refused (the gate
  never runs forced or lossy); the run must have claimed the cards (`/tmp/gpu-status`); multi-card NVIDIA clocks
  must be locked (PERF-6). G0-G4 are the per-gate modules (`tools/gate/g0.py`..`g4.py`) wrapping today's measuring
  tools (build-identical, greedy-identical, KL, speed, feature); GM's steps are `tools/release_gate.py`'s until P0
  item 3 folds them. The card runs themselves are the manager's; the CPU tests judge recorded sample results.
- **Rule traceability** [shipped, P0]: every DECIDED rule of the spec has a test or a gate step naming it
  (`@rule` tags), `tools/spec/trace.py --check` verifies `spec.lock` against the tree's tags, and a rule whose phase
  has not landed carries `pending: Pn` - the pending list may only shrink (VER-1). `spec.lock` today: the memory
  rules sit at `pending: P2`/`P3`, the wire and rank rules at `pending: P5`, the config rules at `pending: P6` -
  108 pending lines, each naming the phase that owes it. Weakening a pinned outcome needs a DECISIONS.md entry
  (VER-3, spec lock).
- **The lints** [shipped]: layering (warn-only until the split lands, `tools/lint/layering.py`), raw allocations
  (`raw_alloc.py` + allowlist), no-include-source (`no_include_source.py`), stdout (`stdout_lint.py` + allowlist),
  the error closed set (`err_lint.py`).
- **The build stamp** (section 3) is the gate's ground: a number from a mismatched or incremental build is void.

---

## 9. Shipped vs 1.4 in progress - the summary

| Piece | State | Where |
|---|---|---|
| One server, one engine process per model, pipe pair | shipped | serve/server.py:1854 |
| Interim text protocol (batch + line drivers) | shipped | serve/qfn_engine.py; serve/server.py:32-45 |
| Wire 3 schema, generated codecs, fuzz/replay | built, not wired | wire/schema.toml; runtime/wire/; serve/wire/; tools/wire/ |
| Startup handshake libraries | built, not called | serve/wire/handshake.py; runtime/wire/handshake.{hpp,cpp} |
| Error envelope, closed ERR set | shipped (1.4 module) | serve/errors.py; tools/lint/err_lint.py |
| Memory ledger library + QFN routed through it | built, not gated | runtime/mem/; engines/qfn/include/strata/core/mem_route.hpp |
| Ledger on /metrics + load table | shipped (dormant until reported) | serve/mem_ledger.py |
| Planner (`--plan`) | library only, not in force | runtime/mem/.../planner.hpp; runtime/mem/src/plan_main.cpp |
| Give-way: QFN's own order + tests | shipped (1.3.10) | engines/qfn/src/core/giveback_policy_test.cpp; vram_giveway_test.cpp |
| Compiled give-way order / policy constants | generated, not consumed | include/saguaro/config/tuning_table_generated.hpp |
| Binding probe + self-test; verdict table Unknown | built, awaits card runs | runtime/mem/.../binding*.hpp; generate.cpp:8642 |
| Ranks 0-9 end to end | designed | expert counters at rank 5: serve/expert_counters.py |
| Conversation store, claims, prefix identity engine-side | designed (QFN's own shipped) | spec.lock LIFE-*/MEM-6 pending |
| Drafting controller, exact verify | shipped per engine | engines/qfn/src/spec/; src/core/verify.cpp |
| One sampler, LogitsWindow | designed | ref/ARCH 3.1, 8 (P8) |
| Artifact::Source, SGPK | designed (five readers today) | src/strata_fmt/; src/ds4/ds4_packinfo.cpp; ... (P8) |
| IMG1 picture ABI + preprocessor base | built, towers not switched | serve/img1.py; serve/preprocess.py |
| exec::Plan + Comm | designed (per-engine TP/EP today) | ref/ARCH 6 (P9) |
| Settings schema + generated docs + env ban | shipped (1.4 module) | config/settings.toml; tools/settings_schema.py; tools/check_env_ban.py |
| Tuning tomls + generated table | generated, not consumed | tuning/*.toml; tools/gen_tuning_table.py |
| Machine-profile calibrate driver | shipped (1.4 module) | tools/calibrate_driver/ |
| Gate entry GS + G0-G4 + GM | built; card runs are the manager's | tools/gate/run.py; tools/release_gate.py |
| Build stamp + clean-rebuild on tree change | shipped (1.3.10) | tools/build_stamp.py; CHANGELOG 1.3.10 |
| spec.lock + trace + @rule tags | shipped (P0) | spec.lock; tools/spec/trace.py |
| gpu::fake + saguaro-fake | shipped (P1) | src/gpu/fake/; models/fake/saguaro_fake.py |
| Toolchain check per card set; OS pin-prep check | shipped (1.4 module) | CHANGELOG 1.4 beta; tools/os_prep.py |
| main() split (P4), server split (P11), model interface (P7) | designed | ref/ARCH 3, 16; ref/PLAN-migration |

---

## 10. Where the design lives

- `ref/ARCH-saguaro.md` - the architecture, round 4 (the process model, threading, the memory model, the unit
  interfaces, the build); `ref/SPEC-saguaro.md` - the rules (CTX/MEM/LIFE/SCHED/DRAFT/DET/ERR/PERS/OBS/PERF/PLAT/CFG/
  BLD/AUTH/VER, each DECIDED with its source); `ref/DECISIONS.md` - the single decision log (D-001..D-041; Ken signs,
  nothing else counts); `ref/PLAN-migration.md` - the phases P0-P11 with their gates and hours.
- `spec.lock` - which rule owes which test, and which phases are pending.
- `CHANGELOG.md` - what shipped, per release; the "1.4 beta (unreleased)" section is what is landing now.
- This page's every file citation was checked against the tree at the int-14c integration point; when code moves,
  the citation moves with it or the sentence goes.