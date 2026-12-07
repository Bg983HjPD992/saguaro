# arch14-handshake - how the server finds, version-checks and talks to each engine binary today

INVENTORY ONLY for the 1.4 architecture rework (Ken 12-06: binaries + one shared core/platform layer + nothing
machine-specific at build time). Every row is `file:line` in this checkout (saguaro/dev @ ec20e9978), what it does,
which engines it touches, and a suggested 1.4 handling. No code was changed.

`ref/` (glm.py, ling.py, load.py, upstream-llama.cpp/) holds the parity reference forward passes and the GGUF
loader - nothing there touches engine discovery, versioning or the wire protocol; not inventoried further.

Engines spoken to today, by driver:

* **QFN batch engine** `saguaro-qfn` (engines/qfn, `STRATA_VERSION`, e.g. 0.1.48; Metal build says
  `0.1.48-metal`), driven by `serve/qfn_engine.py` (batch protocol: GEN/BGEN, T, DONE/BDONE, slots).
* **Line engines** `saguaro-glm`, `saguaro-ds4`, `saguaro-mm3`, `saguaro-hy4`, `saguaro-ik2`, `saguaro-ling`,
  `maya-metal` (one-token-at-a-time GEN/DONE protocol), driven by `StrataEngine` inside `serve/server.py`.
* **Vision encoders** `vision-glm` / `vision-qfn` (llama.cpp mtmd + mmproj; ENC protocol), classes `Vision` in
  both drivers; `strata-device` (a probe binary next to the QFN exe); `strata-sycl.sh` (Intel launcher script).
* **Component packages** `engine-component.json` + hashed files under a components dir (`strata_control/
  engine_component.py`) - the *app/CLI* start path (`component:` references), NOT used by `serve/` to find an
  engine (serve only borrows its arch probes and note strings).

The headline finding: **there is no version handshake between server and engine binary today.** The server never
runs `<exe> --version`, `--help` or `--families`; it identifies the binary by its *file name* (driver choice),
reads a *version string* from two passive sources (a `BUILD.json` beside the exe, an `INFO engine=` line the
engine prints), and adapts to old/new binaries through per-feature fallbacks keyed on READY words, INFO keys and
(exceptively) a byte-grep of the exe. A too-new binary that needs new argv flags or a new protocol line simply
fails or is silently ignored; a too-old one is degraded feature by feature, each fallback hand-written.

## 1. Finding the engine binary (paths)

| file:line | what | engines | suggested 1.4 handling |
|---|---|---|---|
| serve/server.py:27-40 | `engine_kind(cfg)`: driver choice is the **exe's file name** - ends in `qfn` (or `arch: qwen4exp`) -> "batch" (QFN driver), any other exe -> "line"; no exe -> None | all | Replace name-sniffing with an explicit config field (`protocol: batch\|line`) plus a real handshake; names are already ambiguous (`saguaro-qfn-qwen4` was a 1.3.x name migrated at start, serve/server.py:34, saguaro.py:6408) |
| serve/server.py:11410 | `start_qfn`: `cfg["exe"]` made absolute against `cfg["cwd"]` (or process cwd) before spawn | saguaro-qfn | One path-resolution rule for every driver, done once at config load |
| serve/server.py:11951 | line driver passes `cfg["exe"]` **unresolved** to `Popen(cwd=cfg["cwd"])` - relative exe resolves against the child's cwd, not the server's (asymmetric with the QFN path) | line engines | Same single resolution rule; fail fast with the resolved path in the error |
| saguaro.py:930-933, 1404-1416 | `qfn_exe()` = `<build>/qfn/saguaro-qfn(.exe)`; `select_build_backend` rebinds BUILD/EXE/stamps per backend (build, build-hip, build-metal, build-sycl) | all | 1.4: binaries are artifacts of the build, not located by backend-specific folder arithmetic in the launcher |
| saguaro.py:10685, 11348 | setup writes the run config: `{"exe": str(qfn_exe()), "cwd": ROOT/engines/qfn, ...}` - the config JSON is the only place server and binary meet | all | Keep the config as the meeting point, but add a version field the server can check (see §2) |
| saguaro.py:1355-1400 | `fix_config_names` / stamp target renames: configs and MAYA-BUILD.json carry **old program names** and are rewritten at start when the new binary exists | all | 1.4: no rename migrations if binary names are stable artifact identities |
| serve/qfn_engine.py:8-10 | driver appends `engines/qfn` to `sys.path` to import `strata_control` (QFN's Python package) - the *driver* reaches into the engine's source tree | saguaro-qfn | 1.4: the shared core/platform layer should own this package, not a path append into one engine's tree |
| serve/qfn_engine.py:3669-3680 | `engine_binary(exe, cfg)`: for the Intel launcher `strata-sycl.sh` the feature probe reads `SAGUARO_SYCL_BIN` (default `build-sycl-aot/strata`) instead of the script | saguaro-qfn (sycl) | 1.4: launchers and binaries are distinct artifacts; the platform layer resolves "the real binary" once |
| engines/qfn/strata_control/engine_component.py:1-37, 950-975 | component-folder engine packages: `engine-component.json` manifest (schema 1/2), `component:<id>` references, `expand()` resolves with **full SHA-256 verification** at every start; `EngineMissing`/`EngineIntegrityError` are typed, never download | component path (app/CLI, not serve/) | This is the closest thing to a real handshake in the repo - 1.4 should generalize it (manifest + integrity + version bounds) to every engine, replacing BUILD.json/name rules |
| serve/qfn_engine.py:4237-4265 | `hip_auto_devices`: probes `strata-device --list-devices` **next to the exe** (skipped for `component:` refs), parses its text output to pick `HIP_VISIBLE_DEVICES` | saguaro-qfn (hip) | Probe binaries belong to the platform layer with a declared protocol, not a sibling-file convention + text scraping |
| serve/qfn_engine.py:3771-3776 | `drafting_card_class()` uses `engine_component.cuda_archs_present()/hip_archs_present()` (nvidia-smi / KFD scans) to pick the drafter | saguaro-qfn | Machine detection moves to the platform layer; the drafter choice should be a declared capability, not re-probed per start |

## 2. Version strings and version checks

| file:line | what | engines | suggested 1.4 handling |
|---|---|---|---|
| serve/qfn_engine.py:940-943; serve/server.py:1791-1794 | version = `BUILD.json` **beside the exe** (`Path(exe).parent/"BUILD.json"`, `.version`), else None - a file the *build* may or may not write, not the binary's own statement | all | Manifest inside/next to the binary is checked by the server at start; missing manifest = declared minimum, not silent None |
| serve/qfn_engine.py:1070-1073; serve/server.py:1866-1869 | engines that print `INFO engine=<version>` (0.1.8+) **override** the BUILD.json version ("a locally built engine can sit next to another release's BUILD.json") | all | One authoritative version source: the binary's own handshake reply; manifests become advisory |
| engines/qfn/src/program/generate.cpp:14146 | the QFN engine prints its version on the READY-adjacent INFO line: `... engine=STRATA_VERSION` | saguaro-qfn | Keep - but make it *required* and parsed as a handshake, with the server's minimum/maximum bound |
| engines/qfn/CMakeLists.txt:27; engines/qfn/metal/CMakeLists.txt:117 | `STRATA_VERSION="${PROJECT_VERSION}"` compile definition (Metal hardcodes `0.1.48-metal`) | saguaro-qfn | 1.4: version baked at build time is fine (nothing machine-specific), but it must be *exchanged*, not just printed |
| engines/qfn/src/program/generate.cpp:3091-3095 | `strata --version` / `-V` prints `strata <version>` and exits **before any GPU is touched** - exists, cheap, safe; **no Python caller in the repo** (CI smoke only: .github/workflows/windows.yml:90, macos.yml:174) | saguaro-qfn | The handshake can literally be this call extended to JSON; nothing GPU-side runs |
| engines/qfn/src/program/generate.cpp:3097-3100 | `strata --families` prints the GGUF archs the build runs ("setup asks before it installs one") - **no caller yet** | saguaro-qfn | 1.4: model<->binary compatibility check belongs in the handshake, using this |
| engines/qfn/src/program/generate.cpp:3173 | `--help` exits in the option parser before any device call (CI relies on this) | saguaro-qfn | Server never parses `--help`; capability must come from the handshake, not usage text |
| serve/update.py:71-97 | `engine_stale_note`: compares `build*/MAYA-BUILD.json`'s `"src"` hash against `setup.source_hash(ENGINE_SOURCES)` - "the engine was compiled from a source this folder does not have any more"; printed loudly when supervised (serve/server.py:12134-12138) and shown in /health | all | This is source-hash staleness, not a binary version; 1.4 keeps it as a dev-channel nicety, separate from the version handshake |
| saguaro.py:3195-3201, 3497-3502, 2054-2057, 5088, 10154 | MAYA-BUILD.json stamp written per build: `{src, archs, gpu_ids, nvcc, host_compiler, llama, lib_dirs, date, targets, backend}` - **machine-specific** (nvcc path, GPU ids, lib dirs) | all | 1.4 rule "nothing machine-specific at build time" means this stamp shrinks to source hash + version + targets; machine facts move to a runtime-detected platform layer |
| saguaro_version.py:13-27; serve/server.py:204-207 | the *server's* version: `VERSION` file via `installed_version()`; `SAGUARO_VERSION` goes to /health (serve/server.py:9597), the report (:5174) and engine info (:6097) | - | Handshake should compare server version against a declared engine protocol version, not the Saguaro release number |
| engines/qfn/strata_control/engine_component.py:33-34, 66-67, 430-434 | component path *does* version-check: manifest `min_runtime` vs `runtime_version()` (engines/qfn/VERSION) and `min_driver` vs the GPU driver; refusing is typed (`EngineMissing`, exit 5) | component path | The model 1.4 should copy: declared minimums, checked before spawn, plain-language refusal |
| serve/qfn_engine.py:3682-3704 | `effort_end_args`: greps the **exe's bytes** for `b"--tail-role-token"` to decide "the engine is too old for it" (needs 0.1.39+); downgrades with a note instead of failing | saguaro-qfn | Byte-grepping a binary is the last-resort probe; 1.4 replaces it with a capability flag in the handshake reply |

**Nothing enforces a minimum or maximum engine version on the serve path.** The serve/ code never calls
`engine_component.resolve()`/`expand()` (verified: serve imports only `no_package_note`, `is_reference`,
`cuda/hip_archs_present`, and the other strata_control helpers listed in §5).

## 3. Capability detection (what the server learns about the binary after spawn)

| file:line | what | engines | suggested 1.4 handling |
|---|---|---|---|
| serve/server.py:1813-1837 | `READY <ctx> [words...]`: words `stop`, `pause`, `keepread`, `multi=<n>` are the engine's capability statement; `keeps_stopped_read` derived from words + exe-name rules | line engines | READY is the de-facto handshake; 1.4 makes it carry a version + capability list explicitly |
| serve/server.py:1820, 1872-1898, 1835 | fallbacks for binaries built before the words: `maya-metal` name rule, `engine_kind=ik2/hy4/mm3` INFO rules, the ik2 `pause`-without-`keepread` pair analysis (G9/I3) | line engines | Each fallback is a hand-written archaeology comment; a capability list retires all of them |
| serve/qfn_engine.py:1015-1020 | QFN READY: `max_context`, `can_stop`, `ready_words` tuple kept verbatim | saguaro-qfn | same |
| serve/qfn_engine.py:1091-1123 | INFO keys set behaviour: `batch_slots`, `batch_groups`, `slot_admit`, `slot_keepread`, `slot_keep` (asked vs run reconciled with a printed note); unknown keys are simply stored | saguaro-qfn | Keep the "engine says what it runs" principle; declare the key set in the handshake so unknown-key drift is loud |
| serve/qfn_engine.py:1667-1676 | `vision_room()`: elastic encoder allowed only if INFO says `vision_lend=1` or `vram_elastic=1` | saguaro-qfn | capability flag - good pattern for 1.4 |
| serve/server.py:1795, 1872-1876 | ik2 prints plain start lines before INFO; server keeps first 400 lines (`head`) and re-parses facts from them (`ik2_log_facts`) | saguaro-ik2 | Pre-READY stdout is unstructured; handshake should happen before any model loading |
| serve/server.py:1954-1979 | `INFO vision=ds4\|mm3\|hy4\|off` selects in-engine vision towers | ds4, mm3, hy4 | feature negotiated by INFO word - same pattern, fine to keep if declared |

## 4. Talking to the binary: pipes, argv and the wire protocols

Spawn (both drivers): `<exe> --serve <args...>`, stdin/stdout text pipes (utf-8, line-buffered), stderr to the log
file or a stamped pipe; one newline-delimited text protocol per direction.

| file:line | what | engines | suggested 1.4 handling |
|---|---|---|---|
| serve/qfn_engine.py:984-986 | QFN spawn via `popen()` wrapper (qfn_engine.py:43-55: Windows WinError 4551/1260 -> plain words) -> `lifeline.popen` | saguaro-qfn | keep; wrapper belongs to the shared layer |
| serve/lifeline.py:235-256 | `lifeline.popen`: child cannot outlive the server (PDEATHSIG on Linux, anchor thread, job object on Windows via serve/winjob.py:93) | all | shared core/platform layer material - already isolated, keep |
| serve/server.py:1771-1773, 11162-11213 | line driver spawns with raw `subprocess.Popen` + `track_spawned`/`end_spawned` (atexit) - does **not** go through lifeline | line engines | unify on the lifeline spawn |
| serve/qfn_engine.py:193-205 | `end_leftover_engines(exe)` before spawn: kills recorded/orphan processes of exactly this exe running `--serve` (strata_control/procs.py; `SAGUARO_KEEP_LEFTOVERS=1` off) | saguaro-qfn | process lifecycle is platform-layer work; exe-name matching again |
| serve/server.py:2513-2529, 2781 | line protocol out: `GEN <max_new><keys> <ids...>` / `GENI <max_new><keys> <embeddings-file>`; keys built by `gen_keys` (server.py:2346) | line engines | protocol version should prefix or accompany these lines |
| serve/server.py:2647, 2945-2967, 2760, 1966 | control in: `STOP`, `PAUSE` / `PAUSE keep`, `WRAP`, `QUIT` | line engines | same |
| serve/server.py:1797-1837, 1978-1996, 2566-2691 | line protocol back: `READY`, `INFO k=v`, `VRAM`, `NOTE`, `T <id>`, `LP`, `PP`, `STAT`, `DONE`, `ERR`, `END` (END = engine ending after this DONE); unknown lines ignored by the pump | line engines | unknown-line tolerance is why a *newer* binary mostly works; a *newer* binary that changes DONE fields breaks silently |
| serve/qfn_engine.py:2333-2345, 2206 | QFN batch out: `BGEN <slot> <max_new><keys> <ids...>` / `BGENI ...`; solo reads on the control lines: `GEN`/`GENI` | saguaro-qfn | same |
| serve/qfn_engine.py:1926, 2229, 2361, 2468-2497, 1785, 3125 | control in: `BSTOP <slot>`, `BYIELD <slot>`, `STOP`, `STOP\nQUIT` | saguaro-qfn | same |
| serve/qfn_engine.py:702-703, 1264, 1835-1843, 1485-1634 | batch lines back: `BT`, `BDONE <slot> <produced> <finish> <ms> [hits lookups drafts...]`, `BRP`, `BRA <slot> <0\|1> [cancel kept=<n>]`, `BRE`, `BQ <slot> 1`, `BADM`, `YIELDED`, `DONE`, `PP`, `RDONE`, `RHB`, `STAT`, `ERR`, `INFO` | saguaro-qfn | slot-line vocabulary is the biggest protocol surface; 1.4 should version it as a unit |
| serve/server.py:11422-11447 | `_VlenLines`: diverts `VLENT`/`VRECLAIMED`/`ERR VLEND:`/`ERR VRECLAIM:` and periodic `VRAM dev=` lines out of the request stream | saguaro-qfn | side-channel lines interleaved on one pipe - a handshake-declared channel layout would remove the divert hack |
| serve/qfn_engine.py:1636-1665 | `VRAM [mib]` command between requests, answered by a `VRAM k=v` line or `ERR` | saguaro-qfn | fine; declare it |
| serve/qfn_engine.py:1678-1753 | per-request sampling rides the GEN line as `temperature= top_p= top_k= min_p= penalty_*= seed= pcie_frac= spec_min_p= pipe= aux_cpus= ckpt= cont= img_keys= pin= cvec=` (+ turbo, logit-bias keys) | all | key spellings are duplicated between driver and engine with no shared definition; 1.4: one schema |
| serve/qfn_engine.py:931, 1804-1810 | `PP` line gained fields over time (`new_read=`, `read_ms=`); missing field = "an older engine" (None) | saguaro-qfn | optional-field drift handled per field; a protocol version retires the guesses |
| serve/server.py:3079-3156; serve/qfn_engine.py:3255-3625 | vision encoders: `vision-glm`/`vision-qfn` read `ENC <image> <out>` (paths relative to the encoder's cwd), answer READY/QUIT; QFN's is elastic (idle VLEND/VRECLAIM, qfn_engine.py:3293) | glm, qfn | encoders are binaries too - same handshake |
| serve/server.py:3447-3490 | `vision_footprint`: runs `<vision-exe> --mmproj ... --measure`, parses one `MEM` stdout line, caches per file+size+mtime+gpu in vision-memory.json | glm, qfn | a second, unary protocol on the same binary; declare `--measure` output in the handshake |
| engines/qfn/src/program/generate.cpp:3165-3180 | engine argv parsing: unknown/missing-value args exit 2 with a message | saguaro-qfn | a newer server sending a new flag to an older binary = exit 2 = EngineDied at start; the handshake must gate flags |

## 5. Environment passing

| file:line | what | engines | suggested 1.4 handling |
|---|---|---|---|
| serve/server.py:3571-3627 | `child_env(cfg)`: `os.environ` + config `"env"` (stringified); `CUDA_VISIBLE_DEVICES`/`HIP_VISIBLE_DEVICES`/`CUDA_DEVICE_ORDER` from `cfg["gpu"]`; legacy bare `DS4_X`/`HY4_X` vars get a "not read any more" note; hy4/ik2 measurement-file vars; `SAGUARO_GLM_VISION_MMPROJ`; `lib_dirs` prepended to PATH/LD_LIBRARY_PATH | line engines | config->env is the only channel; 1.4: declare which vars the binary reads (handshake can echo unknown-var warnings) |
| serve/qfn_engine.py:4281-4310 | QFN `child_env`: same shape + `gpu_all_off` (empty CUDA/HIP_VISIBLE_DEVICES), DeepSeek slot vars, strict-offline policy applied **last** so a profile cannot undo it | saguaro-qfn | two near-duplicate child_env implementations - unify in the shared layer |
| serve/server.py:11394-11395 | `start_qfn`: `QE.child_env(cfg)` + `configure_batch_telemetry_env` (qfn_engine.py:782-789) | saguaro-qfn | same |
| serve/server.py:1858-1864 | `INFO reserve_short=<MiB>` -> re-spawn once with `SAGUARO_RESERVE_RESTARTED=1` (env as restart-control channel) | line engines | env doubles as state channel; handshake should carry reserve negotiation |
| serve/qfn_engine.py:69-80 | `SAGUARO_FATAL_EXIT_S`, `SAGUARO_SHUTDOWN_S`: server-side budgets mirroring engine behaviour | saguaro-qfn | deployment knobs; keep, document in the shared layer |
| serve/qfn_engine.py:3838-3859 | `SAGUARO_REPEATABLE` read by the server **the same way the engine reads it** (C atoi rule) so arg sanitizing matches (qfn_engine.py:3883-3897: engine exits 2 on conflicting settings; server pre-filters and says each drop) | saguaro-qfn | duplicated switch semantics across the boundary - exactly what a handshake capability avoids |
| serve/qfn_engine.py:4269-4279 | `SAGUARO_DS4_SLOT_*` defaults set by the server, engine reads them | ds4 | same pattern |

## 6. What breaks when the binary is older / newer than the server

| file:line | situation | engines | suggested 1.4 handling |
|---|---|---|---|
| serve/qfn_engine.py:61-68 (P124s) | older engine does not self-exit after a fatal ERR line: server waits `ENGINE_FATAL_EXIT_S` (10 s) then SIGKILLs | saguaro-qfn | graceful-degradation timer; a version bound would instead refuse or warn at start |
| serve/server.py:1825-1831, 1877-1898 | binary built before `keepread`/`pause` words: name/kind fallbacks decide read-keep behaviour; wrong guess = a cut read rewinds or a kept read is thrown away | line engines | capability list, no inference |
| serve/server.py:1835 | older MM3 (no words) assumed to keep cancelled reads | mm3 | same |
| serve/qfn_engine.py:931, 1804-1810 | older engine's `PP` lacks `read_ms=`/`new_read=`: progress fields are None, UI degrades | saguaro-qfn | optional fields fine while declared |
| serve/qfn_engine.py:1070-1073 | stale BUILD.json beside a locally built binary: wrong version *displayed* until INFO engine= overrides (pre-0.1.8 binaries have no INFO engine=, so a stale manifest lies) | all | binary-stated version only |
| serve/qfn_engine.py:3698-3701 | engine older than 0.1.39 (no `--tail-role-token`): `effort_position: end` silently downgrades with a printed note | saguaro-qfn | declare minimum version per config feature |
| serve/qfn_engine.py:3883-3897 | engine **refuses** conflicting settings with exit 2 (bl33 `--repeatable`); server mirrors the refusal rules by hand or the start dies | saguaro-qfn | validation belongs on one side, declared |
| (absence) | newer binary printing new stdout lines: pump ignores unknown lines (serve/server.py:1978+, qfn_engine.py:1163+) - mostly harmless, except lines that must be diverted (`_VlenLines`) or parsed positionally (`BDONE` fields, `RDONE`) | all | protocol version + additive-only rule |
| (absence) | newer server sending a flag/word the older binary does not know: engine exits 2 (generate.cpp:3165-3180 pattern) or ignores the word; start fails as EngineDied with the engine's usage text, or behaviour silently differs | all | handshake gates argv by declared capabilities |
| (absence) | no minimum-version check anywhere on the serve path: an arbitrarily old binary is started and degraded feature by feature; only the component path checks `min_runtime`/`min_driver` (engine_component.py:33-34) | all | add declared min/max protocol version to the handshake, checked before model load |
| serve/update.py:71-97 | server newer than the *build* (git pull moved sources): stale-note only; the old binary keeps running | all | keep as advisory; version handshake makes the common case explicit |

## 7. Summary for the 1.4 rework

1. **One handshake, before `--serve`.** The binary already answers `--version` cheaply and safely
   (generate.cpp:3091-3095, pre-GPU). Extend that call (or a `--handshake` on the pipe) to exchange: binary
   version (`STRATA_VERSION`), protocol version(s) it speaks (line / batch / ENC / measure), capability words and
   INFO keys it honours, argv flags it knows, and its minimum server/protocol version. The server refuses or
   degrades *by declaration* instead of by name suffixes, word inference and byte-greps.
2. **The manifest pattern already exists** in `strata_control/engine_component.py` (schema, hashes, min_runtime,
   min_driver, typed refusals). Generalize it from the component folder to every engine binary; retire
   BUILD.json-beside-exe and MAYA-BUILD.json's machine-specific fields (nvcc paths, GPU ids) per the
   "nothing machine-specific at build time" rule.
3. **Protocols need versions and one schema.** GEN/BGEN sampling keys, DONE/BDONE fields, PP/RDONE/RHB optional
   fields and the slot-line vocabulary are duplicated between driver and engine with no shared definition; the
   `_VlenLines` divert and the `head`-line re-parsing (ik2) are symptoms of one undeclared multiplexed pipe.
4. **Environment is an undeclared channel.** `child_env` duplicated per driver, `SAGUARO_*` vars read with
   mirrored semantics (SAGUARO_REPEATABLE), env used as restart state (SAGUARO_RESERVE_RESTARTED). The handshake
   should name what the binary reads.
5. **Path/name conventions to retire:** driver picked by exe suffix (server.py:27-40), `saguaro-qfn-qwen4` ->
   `saguaro-qfn` migration, `strata-device` as a sibling file, `strata-sycl.sh` indirection, relative-exe
   resolution asymmetry between the two drivers.