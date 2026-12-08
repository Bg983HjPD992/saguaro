# Saguaro 1.4 — PLAN-DRAFT

A draft of the 1.4 plan, built from the local arch14 inventories. It is a plan document only: it changes no
code, builds nothing and runs nothing. The Opus 1.4 plan is deferred while Ken has token-saving mode on; this
draft groups the inventories into five phases so the work can be picked up without re-reading everything.

**Direction (Ken 12-06):** binaries + one shared core/platform layer + nothing machine-specific at build time.
One binary per program, built once for a matrix of architectures, with every machine choice (CPU ISA tier, GPU
arch, memory capabilities) detected at run time.

**Base:** `saguaro/dev` @ `ec20e9978`.

**Sources** (each is `docs/design/arch14/<name>.md` on its own branch; line numbers in those docs are that
branch's base):

| inventory | branch |
|---|---|
| `SUMMARY.md` (the distilled input this draft re-groups) | `saguaro/q1-arch14-summary` |
| `build-flags.md` | `saguaro/q1-arch14-build-flags` |
| `cpu-simd.md` | `saguaro/q1-arch14-cpu-simd` |
| `dependencies.md` | `saguaro/q1-arch14-deps` |
| `gpuless-ci.md` | `saguaro/q1-arch14-gpuless-ci` |
| `handshake.md` | `saguaro/q1-arch14-handshake` |
| `arch14-kernel-libs.md` | `saguaro/q1-arch14-kernel-libs` |
| `legacy-names.md` | `saguaro/q1-arch14-legacy-names` |
| `ondisk-formats.md` | `saguaro/q1-arch14-ondisk-formats` |
| `arch14-platform-dup.md` | `saguaro/q1-arch14-platform-dup` |

Note: the SUMMARY says the ondisk-formats inventory was missing (its OQ-0). It has since landed on
`saguaro/q1-arch14-ondisk-formats` (reviewed MERGE-WITH-NITS), so phase 3 below is planned from the real
inventory, not inferred.

**How to read the hours:** rough planning estimates for one agent doing the item (read, change, verify on CPU
where possible, commit) — not a commitment, not wall-clock. Ranges reflect "the inventories already say exactly
what to do" vs "this needs a design decision first". GPU verification is always the manager's; each phase lists
what must be measured on cards.

---

## Phase 1 — one platform layer + runtime CPU dispatch + version handshake

The rework itself. Three pieces that only work together: one `platform/` library every engine builds on, CPU
kernels compiled once and chosen at run time, and one declared handshake between the server and each engine
binary so nothing is guessed from file names, version strings or byte-greps.

### Work items

| id | item | source | rough agent-hours | depends |
|---|---|---|---|---|
| 1.1 | **Decisions first.** Settle the shared namespace + include-tree name (`saguaro::` / `include/saguaro/`?); whether ggml-cpu is in scope or 1.4 replaces its CPU lane; `maya-metal` keep-vs-rename and the `maya:*` metrics namespace; the wire release-window rule for phase 3's dual-reads. Also the cheap dead-reference cleanup the build-flags inventory found: stale `win_simd_features` call, dead `SAGUARO_ENABLE_SYCL` option, dead `glm_dsa.cmake` include, frozen `STRATA_VERSION="0.1.48-metal"` in the Metal build. | legacy-names OQ1–3; cpu-simd OQ; build-flags §8; SUMMARY A1–A5 | 8–16 | first; blocks 1.3–1.5 and 3.3 |
| 1.2 | **Widen the CPU-only test surface first**, so every later change has a green baseline to break: fix the test-suite defaults (`tests/CMakeLists.txt` was never committed, so both ctest suites silently default OFF; the Catch2 path is dead); guard `expert_parity` on `EXISTS pack/full/experts.bin`; add the ctest CPU job (configure `-DMAYA_BUILD_TESTS=ON` with no toolkit, `ctest -E expert_parity` → +76 Linux tests; optionally `engines/qfn` standalone → +~119); move the ~24 trapped host-only tests (30 registrations) out of the GPU gate; fold `tests.yml`'s ten hand-compiled `c++` steps into the ctest job; decide the 18 orphan `tests/` GPU-era programs and delete the dead `engines/qfn/tests/sycl/test_setup_intel_prefill.py`. | gpuless-ci §2–§4; SUMMARY B1–B5 | 24–44 | first in phase 1; pairs with 1.3 |
| 1.3 | **The shared platform layer.** One `platform/` library, header-only where engines cannot link each other (the `aux_cpus.hpp` rule), compiled once for all binaries; everything below it runtime-detected. Sub-items, in order: `platform::memory` (strata's superset copy wins; merge the two `PinnedArena` twins; migrate the five raw-`cudaHost*` engines — 306 occurrences — onto it) (30–40); `platform::arena` (merge `granule_arena.hpp` and `address_range.hpp`'s four identical primitives) (15–20); `platform::vmm` (ONE wrapper in strata's `vmm.cpp` shape with runtime detection and `vmm_last_error`; reduce the seven Range/Pool classes to growth policies; **delete the five CMake `*_HIP_VMM` probes**) (25–35); `platform::threads` (one cpulist parser, one topology reader, one affinity API; converge the two CPU pools, 576 vs 1502 lines) (20–30); `platform::direct_file` (the strata copy as the one async unbuffered reader; DS4's refusal registry and ling's calibration become policies; one 4096 alignment constant) (10–15); `platform::host` (the RAM/commit/DXGI/macOS/PSI readings family, one `give_back` policy) (15–20); `platform::misc` (`fatal_trace`, env helpers, `idle_gate`, populate/advise API) (8–12); deduplicate `ggml-common.h` and move `strata_control` + the two `strata_tokenizer` copies into the shared layer (8–12). | platform-dup (whole); dependencies §2; SUMMARY D1–D8 | 131–184 | 1.1 (namespace), 1.2 (baseline) |
| 1.4 | **Runtime CPU dispatch.** One shared CPU-kernel library compiled once at a fixed floor with run-time dispatch, replacing the per-source ISA flags (root `CMakeLists.txt:2079-2264`, qfn `:1830-1985`) — the biggest block; the `SAGUARO_FORCE_ISA`/CPUID machinery and `native_expert.cpp` dispatch model already exist (40–60). Fold the compile-gated SIMD copies (`SAGUARO_AVXVNNI`, `MAYA_CPU_VNNI_EMULATE`, `MAYA_IQV_SPLIT`) into the existing runtime probes so the code is always present (10–15). Fix the dispatch gaps for a universal binary: MM3 host helpers (AVX2+FMA assumed, no probe, no fallback), DS4 all-reduce (`ds4_host_ar.cpp:64` no probe), the MSVC `target()`-empty path (per 1.1's MSVC decision) (10–20). Implement the ggml-cpu decision from 1.1: runtime-dispatched ggml, or the shared layer replaces its CPU lane; drop `GGML_NATIVE`/`win_cpu_guard` host-native paths (15–25). | build-flags §9.1; cpu-simd §3/§4/§8/§9; SUMMARY E1–E3, E6 | 75–120 | 1.1, 1.3 (threads/pool) |
| 1.5 | **The version handshake.** One declared exchange before `--serve`: extend `--version` (or a `--handshake` on the pipe) to carry binary version, protocol version(s) (line/batch/ENC/measure), capability words + INFO keys, argv flags, and min/max server/protocol version; the server refuses or degrades **by declaration** instead of by exe-name suffixes, READY-word inference and the exe byte-grep (15–25). Generalize the `engine_component.py` manifest (schema, hashes, `min_runtime`, `min_driver`, typed refusals) to every engine; retire BUILD.json-beside-exe and MAYA-BUILD.json's machine-specific fields (15–20). Protocol versions + one schema for the duplicated GEN/BGEN sampling keys, DONE/BDONE fields, PP/RDONE/RHB optional fields and the slot-line vocabulary (the `_VlenLines` divert and ik2 `head`-line re-parsing are symptoms) (20–30). Declare the environment channel: unify the two near-duplicate `child_env` implementations; name which `SAGUARO_*` vars the binary reads (10–15). Retire the path/name conventions: driver-by-exe-suffix, `strata-device` sibling-file convention, `strata-sycl.sh` indirection, the two drivers' asymmetric exe resolution (8–12). | handshake §7; SUMMARY G1–G5 | 68–102 | 1.1; stable binary names (3.3's C2 if run first) |

**Phase 1 total: ~306–466 agent-hours.** The critical path. 1.3's `platform::memory` and 1.4's shared
CPU-kernel lib are the two giant items.

### Risks

- **Scale of the merge.** The platform layer absorbs code from eight engine trees that have drifted apart
  (platform-dup's drift list: 12 diverged families). Every fix that landed twice or zero times today must be
  re-verified once. Mitigation: 1.2's widened CPU-only suite is the regression net; land sub-libraries
  one at a time, each with its tests moved out of the GPU gate.
- **The 306 raw `cudaHost*` call sites** (ds4/hy4/ik2/mm3/ling) are the single biggest mechanical migration;
  a wrong register/give-back conversion shows up only under memory pressure on a card. CPU tests cover the API
  shape; card runs cover the behaviour (below).
- **Dispatch gaps are silent.** MM3 and DS4 all-reduce assume AVX2+FMA with no probe today; a universal binary
  must not execute those paths on a CPU without them. The fix is small but must be verified per tier
  (`SAGUARO_FORCE_AVX2`/`SAGUARO_FORCE_ISA` already exist for this).
- **The handshake touches every driver↔engine pair at once.** Old and new binaries must interoperate during
  the rollout window: the server keeps its current fallbacks until every engine speaks the handshake, then
  removes them in a later release (the C122 one-release-window precedent).
- **MSVC uncertainty.** If the model engines must build on MSVC, the empty `target()` path is a real gap, not
  a documentation note. 1.1 must answer it before 1.4's dispatch work is scoped.

### What must be measured on cards (the manager's)

- CPU-dispatch tiers on real hardware: expert-lane throughput per tier (AVX-512 / AVX2 / AVX1 / scalar) on at
  least one AVX-512 box, one AVX2 box and one older box, forced with `SAGUARO_FORCE_ISA`/`SAGUARO_FORCE_AVX2`,
  before and after 1.4 — no regression on any tier.
- The migrated pinned-memory engines (ds4/hy4/ik2/mm3/ling) under real load: elastic K/V growth, park/unpark,
  the SSD expert tier, on each card family — the `platform::memory`/`platform::arena` conversions must not
  change VRAM/RAM behaviour.
- `platform::vmm`'s runtime detection on real drivers: CUDA (Pascal→Blackwell) and ROCm (gfx10xx–gfx12xx,
  including a wave64 CDNA box), with and without hipMemCreate — the five deleted CMake probes must be replaced
  by correct run-time answers.
- The handshake end-to-end: every engine binary started through `serve/` on a card box, old server ↔ new
  engine and new server ↔ old engine both degrading as declared.

---

## Phase 2 — per-arch kernel libraries + PTX fallback

Make the GPU side follow the same rule: the binary is built once for a supported range of architectures, the
arch-specific code lives in named per-arch libraries the host engine picks at run time, and "which archs does
this cover" is declarative data, not a compile-time string.

### Work items

| id | item | source | rough agent-hours | depends |
|---|---|---|---|---|
| 2.1 | **Per-arch GPU kernel libs + one arch resolver.** Collapse the per-engine arch filters and `native` resolution (root `CMakeLists.txt:228-324`, `:1180-1192`, `:1438-1456`, `:1611-1638`; qfn `:269-319`) into one supported range and per-arch libs. The existing models: `strata_kq`'s ABI (`mmq_kq_abi.hpp`, `STRATA_KQ_ABI_VERSION 2`, dlopen), ik2's `90a` special case, `strata_mmq_w4a4`'s `12xa` with a run-time W4A8 fallback. Arch coverage (including the HIP validated/community/unvalidated gfx classes and the per-engine CC floors `MIN_CC`/`DS4_MIN_CC`/`MM3_MIN_CC`/…) becomes lib metadata read by build and setup alike. | kernel-libs §1–§3/§6; build-flags §1.2; SUMMARY E4 | 30–50 | 1.1 (ggml-cpu scope), 1.3 (vmm) |
| 2.2 | **Runtime probes replace build-time defines.** `MAYA_HIP_ARCHS`, `SAGUARO_HIP_ARCHS`, `SAGUARO_VISION_HIP_ARCHS`, the five `*_HIP_VMM` (done in 1.3), `MAYA_HAS_WMMA`, `SAGUARO_NATIVE_EXPERTS` — `gpu_arch.h` (vision-qfn), `arch_defaults.cpp` and qfn's `vmm.cpp` already show the runtime-probe pattern; apply it everywhere. Unify the arch-list tables (qfn's knows gfx1151/gfx1152, the root's does not). | build-flags §9.3/§8-OQ5; kernel-libs §4; SUMMARY E5 | 20–30 | 1.3 |
| 2.3 | **PTX fallback decision + implementation.** Today there is **no embedded PTX and no driver JIT anywhere**: every target compiles real SASS for exactly the named arch list, and a binary runs only on the archs it was built for (the run-time guards in `device.cu` and ds4's `tc_ok` are the only safety net). Decide: embed virtual-arch PTX per lib so an unknown-but-newer card JITs (with measured first-run cost), or keep SASS-only libs with the declared refusal. Either way each lib names its archs declaratively and the engine reports what it found. | kernel-libs §5/§7-OQ3 | 10–20 | 2.1 |
| 2.4 | **Arch-specific defaults → runtime policy tables.** `gfx12_platform_defaults.hpp` and friends become a runtime policy table; `nv_defaults.cpp`'s per-arch env tables (sm_86/sm_75/sm_60/sm_61) become lib metadata the engine applies for the card it found; the per-engine CC floors collapse to one supported range. | kernel-libs §6; platform-dup §F; build-flags §5; SUMMARY E7 | 8–12 | 2.1 |
| 2.5 | **Kernel-source duplication decision.** The engines deliberately duplicate kernel sources (`src/hy4/ds4` vs `src/ds4`, `MAYA_DS4_IQ_ONLY`, `DS4_IQ_MIN_FORMS`, `MAYA_LING_SWIGLU`): per-arch libs force the choice — one kernel source set with per-engine defines, or per-engine libs. Also decide whether `strata_kq`'s static CUDA runtime + private `ggml_cuda_host` copy stays isolated or the libs share the runtime. The vision helpers' `native` arch builds come off the list here too. | kernel-libs §7-OQ1/OQ2/OQ4 | 4–8 (decision) | 2.1 |
| 2.6 | **One vendored ggml.** Remove the three `FetchContent`s (root `:2203`, `metal_backend.cmake:37`, qfn `:1923`) and `setup.py`'s install-time download; pre-apply `mmq-fused-swiglu.patch` + the two Metal patches + the TQ overlay into the vendored copy; keep the one llama.cpp pin (`3cf03257`) as the single source, stated in one place next to the citation pin (`272aad8b9`) so they cannot drift. Decide the third fork (agentionai/llama.cpp `073bc9e68`, trellis types): vendor fully or drop trellis from the release. | dependencies §1/§2/§7; SUMMARY F1/F2 | 24–38 | 1.1 (ggml-cpu scope); pairs with 1.4 |

**Phase 2 total: ~96–158 agent-hours.**

### Risks

- **VRAM and binary-size budgets.** `strata_kq`'s four K-quant instances ≈ 3.8 MB VRAM; `strata_kq_tab`'s nine
  pointer-table instances add ~15 MB binary and 36–38 MiB VRAM per GPU (sm_86) and ~70% of upstream MMQ compile
  time per arch (175 s at sm_86). Per-arch libs make these numbers per-lib; the run-time loader must budget
  them and the manifest must carry them.
- **Compile-time matrix.** One binary for a supported range means building every arch lib; the build farm, not
  the user's PC, pays it. The toolkit-per-arch problem (CUDA 12.x for Pascal/Volta, ≥12.8 for Blackwell) is
  exactly what prebuilt per-arch libs remove (phase 5), but until then the matrix must be scripted.
- **Parity across archs.** Kernel parity tests exist per engine but run on one card family at a time; a new
  arch lib is a new parity surface. `tools/check_hip_compat.py` and `check_pre75.py` are the static gates; the
  per-arch parity runs are the manager's.
- **PTX JIT first-run cost** (if 2.3 chooses it) is unmeasured anywhere in the repo; a multi-second JIT on
  first start would be a support complaint. Measure before committing to it.

### What must be measured on cards (the manager's)

- Every kernel-parity suite (`glm_*_parity`, `exl3*`, `s2_*`, `iq1_s`, `router_*`, `sampler`, `rope`, qfn's
  `qsa_*`/`*_parity` herd, `native_expert_parity_*`) on **each supported arch**: sm_60/61 (P40/P100), sm_70
  (V100), sm_75 (T4), sm_86, sm_90 (Hopper, incl. the `90a` wgmma path), sm_120/120a (Blackwell, incl. w4a4
  and its W4A8 fallback), and the gfx side: gfx1010–1034, gfx1100/1101/1102/1150/1151/1152, gfx1200/1201,
  plus a wave64 CDNA box (gfx908/906/942/950) and MI50 (gfx906) for the qfn compat path.
- The run-time arch refusal path: carry a binary to a card outside its lib list and confirm the clear startup
  message (today's `MAYA_HIP_ARCHS` check pattern) instead of "invalid device function".
- Per-lib VRAM cost on a real card (kq/tab load on/off) and, if 2.3 adds PTX, the JIT first-run latency per
  arch on a card newer than the SASS list.
- The `tc_ok`-style per-device gates and DS4's PDL (sm_90) guard on real hardware.

---

## Phase 3 — on-disk format versions + migrations + legacy renames

Land the final names and the format discipline **before** binaries ship, so a 1.4 release never orphans a user
file. The inventories' headline: three families of on-disk formats with three levels of discipline — engine
state files refuse mismatches by design (fine), pack/profile formats are a mix of versioned and raw-unversioned
(the risk), and server JSON state is half-schemaed.

Ordering note: the renames (3.3) are mechanical and tool-driven, and phase 1's platform layer would ideally
land in the **renamed** tree. In practice 3.3 can run in parallel with 1.3/1.4 once 1.1 fixes the namespace
name — the rename machinery (`tools/saguaro/rename_*.py`, `rename_rules.py`) already passes `--check` at base,
so this is "the same tool run one step further". If a phase runs out of order, the platform work gets renamed
twice; budget for that only if unavoidable.

### Work items

| id | item | source | rough agent-hours | depends |
|---|---|---|---|---|
| 3.1 | **Format versions before any rename or layout change.** (a) The three raw expert-profile formats are the real risk: DS4 (`uint32[layer][expert]`, no magic, no version), MM3 (same shape), IK2 (`int32,int32,uint64` — a header that looks like dimensions but is not a version). Add a small header (magic + ver + nl + ne, like STRP/LNGP) **with a migration that reads the old size-only shape**, or declare the size-only contract frozen and refuse to rename these files — renaming without a version field lets an old binary read a new file as counts with no error, the worst failure mode in the repo. (b) Pack text indexes (`index.txt`, `ds4.txt`, `tensors.txt`, `mm3.txt`, `hy4.txt`, tokenizer files) carry no version; `native_experts.txt` hides its version in a comment line — give each a parsed version key (strata-pack's `format_version` is the model). (c) Every JSON file the server writes declares a schema, additive-only (the savings ledger, notes, sidecars, `vision-memory.json`, `settings.json`, catalogs get one; turn records/tune history/presets/profiles/engine-component already have). (d) One session-identity schema instead of six hand-rolled strings — LING's LRP2 header (magic + version + engine tag + geometry) is the template. (e) Unify the tuning-table magics (`STRATA_HIPBLASLT_TUNING_V1` vs `MAYA_HIPBLASLT_TUNING_V1` are one format with two magics) with a dual-read. (f) Learned state lives in install state (`var/models/<name>`) only, never in the pack. | ondisk-formats §1–§8; SUMMARY C5 (format half) | 20–30 | 1.1 (window rule) |
| 3.2 | **Dual-read/dual-route migrations** (the only family with real migrations), house pattern = read old, write new, for one release window (`tools/config_names.py`'s note_paths is the working example; the savings ledger's `migrate()` keeping `*.migrated` is the pattern for moved files): `.strata` pack format + magic **keep reading unchanged**; GGUF keys (`strata.ple.*`, arch `strata-embd`/`strata-ple`) dual-read; session/slot identity ids dual-read; cache/tuning magics dual-read; `~/.maya/` dot-names dual-read; `/v1/strata/*` routes dual-route; browser `strata.*` storage keys + `indexedDB("maya")` — decide migrate-vs-fresh (a rename orphans every stored chat otherwise); `strata_tune` config key joins `migrate_configs.py`'s family. Existing migrations (IK2 calib path, config name family, env rename, DS4 slot folder, build-stamp renames, lt-picks copy, `take_learned`) are kept until the last old install is gone. | ondisk-formats §7/§8; legacy-names §7; SUMMARY C5 | 20–30 | 1.1 (release-window rule), 3.1 |
| 3.3 | **The renames, tool-driven, one sweep.** One shared namespace + include tree: `strata::`/`maya::` → shared (11,415 hits / 1,186 files); `include/strata` + `include/maya` → one tree (2,772 / 977); `git mv` + rule-driven `#include` fix, drop the qfn exception (15–25). CMake target/project/binary names take the program's name (`saguaro-glm`, `saguaro-qfn`, …); OUTPUT_NAME mappings and "target keeps its old name" comments disappear; touches every build line, CI workflow, `saguaro.py`, docs (10–15). Finish the log-prefix sweep: extend `LOG_SRC_PATHS` to `engines/qfn/metal` + `engines/qfn/include` (70 prefixes left) + hand-fix usage/`--version` lines (ds4/mm3/ling/qfn) + thread names + User-Agent strings; **keep the two server-parsed prefix lines' spelling** (20–30 range: 5–8). Python module/package renames in one sweep: `strata_tokenizer` (64 refs, converge the two copies), `strata_control` (25 modules), `maya_quants` (28 refs), `maya_bench/changed/golden/import/nightly/quant` + their tests (10–15). Build-time option names: top-level `MAYA_*` → the one shared family; retire the `STRATA_X→MAYA_X` alias shim; kept-`STRATA_` tuning macros take the shared spelling or are documented frozen; **`STRATA_VERSION`/`MAYA_VERSION` values are load-bearing (printed + keyed into saved state) — rename the define, keep the value format** (10–15). | legacy-names §2/§3/§5/§6/§7.9/§8; SUMMARY C1–C4, C6 | 50–78 | 1.1 (namespace name, maya-metal/metrics calls) |

What stays by design (not residue): the Maya quant product names (Maya-S/M/L/XS/S24), the `.strata` format's
name and magic, upstream credits, the rename layer itself, and the history docs.

**Phase 3 total: ~90–138 agent-hours.**

### Risks

- **The raw-profile misread** (3.1a) is the one failure mode that corrupts silently. The header migration must
  ship **before** any rename of `expert-profile.bin`, and the size-only reader must stay for one window.
- **Migration windows are coordination, not code.** Every dual-read needs a rule for how long the old name is
  answered (1.1's decision; the C122 one-release precedent is the model). Too short = orphaned user state;
  too long = the old name never dies.
- **The rename sweep is 11k+ occurrences across 1,186 files.** The tools pass `--check` at base, which is the
  safety net; the risk is the exception lists (the two server-parsed log lines, `prompt_chunks_test.cpp`'s
  deliberate QFN include, the rename tools' own tables) drifting during the sweep.
- **`indexedDB.open("maya", 1)`**: renaming the DB orphans every stored chat in existing browsers unless a
  migration runs. This is a user-data decision, not a mechanical one.
- **Shipped data files** (expert profiles, HY4 hot seeds) referenced by old and new names must ship both names
  for one release.

### What must be measured on cards (the manager's)

- Session/slot **restore across the upgrade** on a card box: a conversation/slot written by the current
  release, resumed by the 1.4 build (identity dual-read), and the reverse direction where the format allows.
- Pack reading on cards after 3.1: a `.strata` pack (ik2/hy4), a native-expert pack (qfn `index.txt` +
  `experts.bin` + `native_experts.txt`), DS4/HY4 `engram.bin` (DSE1/HYE1), the shipped expert profiles
  (STRP + the three migrated raw formats) — each engine loads its real pack and produces the expected output.
- The tuning-table dual-read: a card box with an existing `tools/hip/*.txt` table (old magic) loads it under
  the new reader.

---

## Phase 4 — binaries + CI

Ship built artifacts and give the rework a CI that proves it without a GPU. A binary release ships the built
artifacts and must not fetch or patch at install/configure time.

### Work items

| id | item | source | rough agent-hours | depends |
|---|---|---|---|---|
| 4.1 | **Ship/bundle the GPU runtime libs.** `cudart`+`cublas` (NVIDIA) and the ROCm DLLs `amdhip64`/`rocblas`/`hipblas`/`hipblaslt` per GPU arch (AMD; keep the qfn Windows delay-load pattern); make zstd required-and-vendored or drop pack reading; vendor `gguf-py` beside the shared ggml copy (it ships with the same pin) instead of `sys.path` surgery; assemble the attribution list (ggml MIT, exllamav3 MIT, beellama.cpp MIT, Textual wheels, Strata's notice); **flag the DFlash2 drafter MODEL (CC BY-NC-ND 4.0) in any release checklist — a binary release must not bundle or auto-offer it**. | dependencies §5/§6/§7; SUMMARY F4 | 12–18 | 2.1 (arch list) |
| 4.2 | **Offline Python wheels.** Vendor the `PY_PACKAGES` set (jinja2, numpy, pillow, psutil, jsonschema, regex, pyyaml, tqdm, requests) as wheels like `third_party/wheels` already is for the TUI, so a binary install never touches PyPI. | dependencies §4; SUMMARY F3 | 8–12 | anytime |
| 4.3 | **Drop dead knobs from a release.** `SAGUARO_ORACLE_*` (dormant), Catch2/`tests/` wiring (per 1.2's decision), the micro-benchmarks, the optional oneMKL shim (unless Intel-GPU product is claimed); `data/exl3-exllamav3/*.bin` are test-only fixtures. | dependencies §3/§6/§7; SUMMARY F5 | 4–8 | 1.2 |
| 4.4 | **CI.** The GPU-less ctest job from 1.2 becomes the standing lane (Linux: serve 95 files + tools ~127 files + five checkers + the ctest CPU blocks; optional qfn standalone). Gate the Windows tools suite once a green run proves it (the workflow's own stated plan). Fold the hand-compiled steps in. Platform-shim qfn's Linux-only tests (fork, /proc, sched_setaffinity) behind the platform layer to open a Windows GPU-less run; `pool_affinity_test`'s WIN32/Linux split is the existing pattern. The release-binary build matrix (fixed arch lists per release, phase 2's libs) runs on the build farm, not on users' PCs. | gpuless-ci §1/§3/§4; SUMMARY B2/B4 | 20–34 | 1.2, 2.1 |
| 4.5 | **The release binary itself.** One build per program for the supported arch matrix; the artifacts (engines, per-arch libs, `libstrata_kq*`, vision encoders, runtime DLLs, wheels) ship together; no llama.cpp download, no FetchContent, no PyPI at install time (the source-build path keeps them). | dependencies §6; SUMMARY (F1+H3 half) | 10–20 | 2.6, 4.1–4.4 |

**Phase 4 total: ~54–92 agent-hours.**

### Risks

- **Licensing.** The DFlash2 model's CC BY-NC-ND 4.0 is the one thing a careless release checklist ships by
  accident; the attribution list must be assembled once and checked per release.
- **Per-arch DLL bundling** (ROCm especially) multiplies the release surface; the Windows TheRock-wheel path
  today is machine-specific by nature and must become a bundled, arch-keyed layout.
- **CI drift.** The hand-compiled `c++` steps duplicating ctest targets is today's drift risk; folding them in
  (4.4) is the fix, but until then two lanes can disagree.
- **The first CPU-only ctest job may shake out compile issues** in blocks that have not been built
  CPU-only recently (the gpuless-ci inventory built nothing; the gates say host code, and CI already builds
  eleven of the trapped tests with bare `c++` — strong but not proof).

### What must be measured on cards (the manager's)

- The **T1 quick check** (`tools/ci/check.sh` + `t1.py`) with the release binaries on each card family: build,
  load a model, three greedy requests, hashes — the standing pre-merge runbook (`CONTRIBUTING.md`: V100s).
- The `tools/card_tests/` family (pause/save-restore/elastic/lowmem/park/p40) against a 1.4 release candidate.
- `dequant_bf16_test` (both projects; needs the 38 GB model shards) and the accuracy card half
  (`tools/accuracy/`, llama-perplexity vs the engine) per release.
- The Metal lanes on Mac hardware (`metal_serve_test`, the qfn-metal parity herd, ik2-metal) — contributor-Mac
  territory, unchanged by 1.4 but re-verified after the renames.

---

## Phase 5 — setup/config UX

The user-facing surface that consumes the reworked build: setup picks a release, the config is the one place
server and binary meet, and install never touches the network.

### Work items

| id | item | source | rough agent-hours | depends |
|---|---|---|---|---|
| 5.1 | **Shrink MAYA-BUILD.json** to source hash + version + targets; the machine facts (nvcc path, GPU ids, lib dirs) move to the runtime-detected platform layer. | build-flags §5; handshake §2; SUMMARY H1 | 6–10 | 1.5 |
| 5.2 | **Config JSON as the single server↔binary meeting point**, with a version field the server checks at start (replacing the BUILD.json-beside-exe and name-sniffing discovery). | handshake §1/§2; SUMMARY H2 | 6–10 | 1.5 |
| 5.3 | **Offline install.** The binary release ships the built artifacts + vendored wheels; no llama.cpp download, no FetchContent, no PyPI at install time. | dependencies §6; SUMMARY H3 | 8–12 | 2.6, 4.2, 4.5 |
| 5.4 | **Per-arch prebuilt libs remove the toolkit-per-arch problem** (CUDA 12.x for Pascal/Volta, ≥12.8 for Blackwell): setup picks a release, not a build config; `arch_setting()`/`nvcc_range()`/`check_pc()`'s detection becomes release *selection*, and the per-engine CC floors read the one supported range from the lib manifests. | kernel-libs §5; build-flags §5; SUMMARY H4 | 8–12 | 2.1, 4.5 |

**Phase 5 total: ~28–44 agent-hours.**

### Risks

- **Offline install completeness** is all-or-nothing: one missing wheel or DLL turns "installs anywhere" into
  a support queue. The wheel set must be tested on a network-isated machine per platform.
- **Setup detection vs release selection** is a behaviour change users will notice: a PC whose cards fall
  outside the supported range must get a clear refusal (the `cuda_arch_refusal()` pattern), not a build error.
- **The config version field** must tolerate hand-edited and old configs (the existing `migrate_configs.py`
  family is the precedent).

### What must be measured on cards (the manager's)

- Setup on clean machines with cards, per platform (Linux/Windows/macOS): detect → pick release → install
  offline → first engine start through the handshake → one generation. Including a Pascal/Volta box (the
  toolkit-per-arch case) and a Blackwell box.
- A machine whose GPU is **below** the supported range: confirm the plain-language refusal at setup, and the
  engine's run-time refusal if forced.
- Upgrade-in-place: an existing 1.3.x install (old config names, old build stamps, learned profiles in install
  state) moved onto a 1.4 release — conversations, slots, savings ledger and profiles survive.

---

## Grand total and ordering

| phase | rough agent-hours |
|---|---|
| 1 — platform layer + CPU dispatch + handshake | ~306–466 |
| 2 — per-arch kernel libs + PTX fallback | ~96–158 |
| 3 — format versions + migrations + renames | ~90–138 |
| 4 — binaries + CI | ~54–92 |
| 5 — setup/config UX | ~28–44 |
| **total** | **~574–898** |

Ordering: 1.1 (decisions) blocks everything. 1.2 (test surface) should land before or with 1.3. Phase 3's
renames (3.3) can run in parallel with 1.3/1.4 once 1.1 fixes the namespace name — landing them first means
the platform layer is never renamed twice. Phases 2 and 4 are largely independent of phase 3 and can parallel
once 1.1's decisions are in. Phase 5 is last; it integrates everything. GPU verification for every phase is
the manager's — this plan documents no builds and no GPU runs.

## Open questions (carried from the inventories; for Ken / the Opus plan)

1. The shared namespace / include-tree name (`saguaro::` / `include/saguaro/`?) — 1.1. *(legacy-names OQ1)*
2. Are the model engines (DS4/Hy4/IK2/MM3/Ling) expected to build on MSVC, or GCC/Clang-only? Determines
   whether the `target()`-empty path is a real gap. *(cpu-simd OQ; 1.1)*
3. Is ggml-cpu in scope for "nothing machine-specific at build time", or does 1.4 replace its CPU lane? *(1.1)*
4. Per-file ISA flags (P1) → per-function `target()` (P2) everywhere, or is P1 acceptable? And: measured tier
   pick (DS4 MX `pick_tier()` does) as the house standard, or pure CPUID gating? *(cpu-simd OQ; 1.4)*
5. aarch64: keep ggml-cpu NEON as the compute layer, or write a shared NEON core? (No hand-written NEON today.)
6. `maya-metal` keep-or-rename (user-visible binary) and the `maya:*` metrics namespace (wire name — decide
   with the dashboards, `docs/MONITOR.md`). *(legacy-names OQ2; 1.1)*
7. The wire release-window rule for 3.2's dual-reads (how long the server answers `/v1/strata/*`); the C122
   precedent is the model. *(legacy-names OQ3; 1.1)*
8. `indexedDB.open("maya", 1)` — migrate or fresh? *(legacy-names OQ4; 3.2)*
9. If 1.4 also changes the autotune-table format, one migration replaces three magics' dual-reads. *(3.1e)*
10. `data/expert-profile-qwen4.bin` is referenced (saguaro.py:789) but not in the repo — generated at setup,
    or dead? *(ondisk-formats §9)*
11. The two engram formats (DSE1 vs HYE1) differ in field order and meaning — converge or declare both? *(3.1)*
12. `.strata` (container) and strata-pack (manifest+bins) are two pack formats for two engine families —
    converge or keep two declared containers? *(ondisk-formats §9)*
13. Which engines actually set `SAGUARO_GLM_SLOT_KEEP=1` on a stock install (the GLM slot folder is emptied at
    start otherwise)? One grep before 1.4 changes the folder layout. *(ondisk-formats §9)*
14. `tests/CMakeLists.txt` (the Catch2 suite) was never committed on any branch — wire or delete? *(1.2)*
15. The 18 orphan `tests/` GPU-era programs: delete in 1.4, or move under a card-tests umbrella? *(1.2)*
16. `strata_kq` carries a static CUDA runtime + its own `ggml_cuda_host` symbols — share or keep isolated? *(2.5)*
17. The two upstream pins (build `3cf03257`, citation `272aad8b9`) must not drift into each other; 1.4 says so
    in one place. *(2.6)*
18. Four dead references (stale `win_simd_features`, dead `SAGUARO_ENABLE_SYCL`, dead `glm_dsa.cmake` include,
    frozen Metal `STRATA_VERSION`) — remove or restore? *(1.1)*