# REPORT-port-hip-kv-graphs — the Strata #7884 port (HIP keeps the grown KV chunks mapped) + the #7882 verification (ALREADY-HAVE)

Date: 2026-12-08 · Branch: `saguaro/q1-port-hip-kv-graphs` (base `ec20e9978` = saguaro/dev) · Role: coder, unattended, CPU only

Plan: PLAN-port-hip-kv-graphs.md — "Port EXACTLY what the cited upstream commit(s) do onto our tree" (REPORT-up-strata-1207.md
top-10 items 2 and 3: Strata commits `032fe60b2` (#7882) and `34b21d389` (#7884), read from this worktree's object store).
No GPU runs (the cards serve other work): GPU code was built (compile only), CPU/syntax tests run, every card check is listed
in §5 for the manager. No path outside the worktree was read, listed or written; temp files and build output live under scratch/
(gitignored).

## 0. The two items and the verdict on each

| item | upstream | verdict | what happened |
|---|---|---|---|
| 3. HIP: keep the grown KV chunks mapped, do not remap them under the experts (#7884) | `34b21d389` | **PORTED** (step 1, commit `11e8bed32`) | the keep-mapped fix ported onto our `kvg_trim`, HIP-only, `SAGUARO_KV_GROW_KEEP` (default on = keep; `=0` restores the hand-back) |
| 2. HIP speculative rounds on one-stream graphs (#7882) | `032fe60b2` | **ALREADY-HAVE** — nothing to port (§2) | our HIP MTP path already runs the verify-window graphs on one stream, the window graphs are never off, and the DONE line already carries the draft counters; the survey's own effort note was conditional on this verification, and the verification says our tree does not have the interaction |

License/credit per the survey's check (REPORT-up-strata-1207.md §0/§7.5): Strata is MIT and NOTICE.md already credits it
("Strata (Niko1221 and the Strata contributors) — their MIT License and copyright notices are kept unchanged in LICENSE and
engines/qfn/LICENSE and apply to this code"), so both ports carry the credit we already have; no new license text. The ported
code's comment names the source commit (`34b21d389`, "Strata #7884 ... ported by hand").

## 1. Item 3 (#7884) — the port

### What upstream does

`KvElastic::shrink_to_initial` (q4lite) handed the chunks the KV had taken from the expert range back to
`ElasticExperts::give`, which re-mapped them under the experts (hipMemMap into the expert range, then a host-to-device
copy). On the ROCm 7.10–7.13 runtimes the hip-rx6000 / hip-rx9070 packages bundle (and the public 7.10 / 7.12 gfx103X
runtimes) the first device operation after that re-map faults ("forward: ids H2D: an illegal memory access"): the request
after any context that grew the KV dies, and serve gives up after three restarts. Reproduced upstream on an RX 6700 XT
(gfx1031) and an R9700 (gfx1201); passes on system ROCm 7.16. Taking NEW physical chunks faults the same way — any re-map
into the expert range is the trigger. Upstream's fix: on HIP the chunks stay mapped as KV (nothing handed back, nothing
re-mapped); `STRATA_Q4_ELASTIC_KEEP=0` restores the hand-back; CUDA unchanged. Exact (no arithmetic moves). Measured on the
faulty runtime: hand-back faults after the first 12K request; keep completes all six requests (246 / 233 / 243 tok/s).

### Our counterpart (verified before editing)

The survey pointed at expert_cache.cpp:514 ("the elastic K/V: every chunk mapped now; the K/V may later take some of them
(and give them back)"). The full lifecycle in our tree:

- `kvg_ensure` (engines/qfn/src/program/generate.cpp:9505) grows the elastic K/V: slots just below the prompt path's loan
  give up their experts and their whole chunks are unmapped from the expert cache's VMM range and mapped into the K/V's
  pools (`qsa_kv_elastic_grow`, layer.cpp:1473).
- `kvg_trim` (generate.cpp:9632) — the serve loop's give-back, called when a new request arrives (generate.cpp:23055) —
  is the exact counterpart of upstream's `shrink_to_initial`: `qsa_kv_elastic_shrink` (layer.cpp:1478) unmaps the K/V's
  chunks past the request's cells and hands them over, `kvg_trim` re-maps them into the expert cache's range
  (`r.map_range`) and refills the slots with a host-to-device copy. That re-map into the expert range is the fault trigger
  upstream names. It is the only hand-back site in the tree (`qsa_kv_elastic_shrink` has the one caller; parking does not
  free the K/V's VRAM — #1128's comment and `SAGUARO_KV_GROW_HOLD` both rely on that).

### What changed (commit `11e8bed32`, named paths)

- **engines/qfn/src/program/generate.cpp** (+17): inside `kvg_trim`, right after `if (!kvg.on) return true;` and exactly
  where upstream's guard sits (before any chunk moves), a `#if defined(SAGUARO_USE_HIP)` block: `SAGUARO_KV_GROW_KEEP`
  unset or anything but the literal `"0"` → `return true` — the grown chunks stay mapped as K/V, nothing is handed back,
  nothing is re-mapped under the experts, the next `kvg_ensure` finds them already mapped (`cells <= kvg.cells`), and the
  experts the K/V took stay out of the cache (read from the RAM tier; bounded by the largest context used, not by the
  number of requests — upstream's accepted trade). `SAGUARO_KV_GROW_KEEP=0` restores the hand-back. The check is upstream's
  expression verbatim (`!(v != nullptr && v[0] == '0')`), read once (static), like upstream's.
  - `kvg.spare` stays empty under keep (its only producer is the skipped shrink), so `kvg_ensure`'s take falls to fresh
    chunks exactly as at a cache floor — no other code path moves.
  - The `kvg.lo/top` bookkeeping needs no change: the slots `[lo, top)` "hold no expert; their whole chunks may be with the
    K/V" (the struct's own comment, generate.cpp:9480) already describes the kept state, and the VramLive figure
    (`qsa_kv_elastic_full_bytes - qsa_kv_elastic_mapped_bytes`, generate.cpp:14517) reads true.
  - CUDA builds are unchanged: `SAGUARO_USE_HIP` is defined by the wave32 RDNA backend only
    (engines/qfn/cmake/hip_backend.cmake:106); the gfx906 compat build takes the CUDA branches, and the upstream fault was
    reproduced on the wave32 RDNA runtimes. Metal is likewise outside the guard (and outside the VMM path).
- **tools/test_repeatable_switches.py** (+1): `SAGUARO_KV_GROW_KEEP` joins the NEUTRAL baseline with the rest of the
  `SAGUARO_KV_GROW` family — `apply_repeatable` (generate.cpp:999) touches no kv-grow setting, so `--repeatable` neither
  forces nor pins it, and the choice moves no output (exact). Without this the module's
  `test_every_switch_read_is_classified` fails on the new read (bl33's CI gate).

### Exactness and the switch rule (the plan's "switch default OFF if it changes numerics, else ON only if bit-identical")

The change moves no arithmetic — only which chunks stay mapped where; the K/V's data, the expert weights and every kernel
read the same bytes, so the greedy answers are identical (upstream grades the commit "Exact" too; its measurement is
throughput only). It is therefore **ON by default** (on HIP), with `SAGUARO_KV_GROW_KEEP=0` as the rollback. The repo's exact
tests for an output-level proof are the GPU gates (tools/qfn/kl.py / the golden runs), which need a card: they are listed for
the manager in §5 (the keep-vs-hand-back KL/greedy A/B). The CUDA-side and CPU-side proofs given here are in §4.

## 2. Item 2 (#7882) — ALREADY-HAVE, nothing ported

Upstream's commit does two things, and our tree already has both — verified against the code, not the prose:

1. **"With a drafter loaded in serve mode the start now sets STRATA_Q4_GRAPH=1 and STRATA_Q4_ONE_STREAM=1"** — upstream's
   premise is that q4lite's verify-window graphs are OFF by default on HIP (plain decode being faster without them while the
   shared expert forks a second stream), so `window_ok()` was false and every request decoded plain although INFO said
   spec=mtp. Our tree has no such premise:
   - The verify-window graphs are **never off**: `Verifier::run` captures the T-token graph on first use on every backend
     (verify.cpp:3350, `if (!capture(T, err) || !capture_commit(err)) return false;`) and a capture failure is a request
     error, never a silent plain-decode fallback. No graph-off switch exists anywhere in the tree (searched: no
     `SAGUARO_NO_GRAPH` / `graphs_off` / equivalent reader; the only getenv beside the captures is the `SAGUARO_VERIFY_NODES`
     diagnostic, verify.cpp:2820).
   - The **two-stream fork/join hazard upstream's ONE_STREAM works around is already neutralized on HIP, by our own
     measurement**: the shared-expert fork stream starts off on HIP (`sh_stream_on`, verify.cpp:305 — "On HIP a cross-stream
     event dependency costs more than the shared expert takes to run … the fork off decodes at 62.9 t/s against 43.4 t/s with
     it on", R9700 gfx1201, ROCm 6.4.3; #816 reports the same fall on a gfx1030), so our HIP window graphs run on ONE stream
     — exactly the configuration upstream's GRAPH=1 + ONE_STREAM=1 arrives at. Strix Halo (gfx1151) is the measured
     exception and sets the fork via its arch table.
   - The **MTP drafter creates no side stream on HIP** either (mtp.cpp:629 — "#1240 stopped creating it and its two events";
     commit `ac52c2c75`; gfx103x creates it again for a prompt-read effect, `85f839d80`, unrelated to graphs).
   - And our HIP MTP **does speculate, measured**: docs/BENCHMARKS.md:47 — RX 9070 XT (gfx1201), Qwen4-35B-A3B UD-Q4_K_XL,
     "MTP drafting (Lamina, 89 % accepted)", 108.6 tok/s (v1.3.2-rc1); docs/AMD_SAGUARO.md:14 — "drafts with its MTP block
     like NVIDIA". (The old release-notes-1.2.10.md:20 line "On AMD drafting stays off for now (it still hangs on gfx1201)"
     is superseded by both.) `use_mtp` is `!o.mtp.empty()` with no HIP gate (generate.cpp:10075, :27296).
   Porting upstream's setenv block would set environment variables **nothing in our tree reads** (there is no
   SAGUARO_GRAPH / one-stream switch to set — searched) — dead code. The survey's own effort note for this item was
   conditional on exactly this verification ("after verifying our QFN's HIP MTP path has the same window_ok()/graph
   interaction"); the verification's answer is: our tree does not have the interaction.
2. **"report offered / accepted drafts in DONE"** — our serve DONE line already carries the request's own draft counters
   (`draft_accepted`, `draft_offered`, generate.cpp:26258; fields 7 and 8 of the DONE line), per request, not "0 0".

The one thing upstream's item still owes us is the **card confirmation** the survey asked for (§6 item 1: "confirm our HIP
MTP speculation actually engages"): the card script's optional MTP arm does it on the card (§5, item 5).

## 3. What changed, files

- `engines/qfn/src/program/generate.cpp` — the #7884 port (§1), +17 lines, one HIP-guarded block in `kvg_trim`.
- `tools/test_repeatable_switches.py` — the new switch classified NEUTRAL (§1), +1 line.
- `scratch/port-hip-kv-graphs/run.sh` — the manager's card batch (§5; scratch/ is gitignored, so not committed — the house
  place for a task's card script).
- `scratch/port-hip-kv-graphs/keep_block_check.cpp`, `keep_block.inc` — the flipped-guard syntax check's sources (§4).
- `scratch/build-port-hip-kv-graphs/` — the compile verification's build dir (new dir, nice -n 19; gitignored).
- Commits: `11e8bed32` (step 1: the port + the switch classification; named paths, no attribution lines) and this report's
  own commit (force-added past the shared info/exclude that names REPORT-*.md, the house way). PLAN-port-hip-kv-graphs.md
  stays uncommitted, per the plan and the precedent. No other file touched; serve/ and tools/saguaro/ untouched (the
  generated-file rule is not engaged — no engine source under tools/saguaro/ changed).

## 4. Tests run and their results (CPU only; no GPU binary, no engine run, no nvidia-smi)

1. **`tools.test_repeatable_switches`** (the bl33 switch-list gate, venv python): `5 OK` — the new read is classified, the
   lists neither overlap nor go stale.
2. **Compile of the changed TU** — the QFN build, new dir, nice -n 19: `cmake -S engines/qfn -B
   scratch/build-port-hip-kv-graphs -G Ninja -DCMAKE_BUILD_TYPE=Debug -DSAGUARO_ENABLE_CUDA=ON
   -DCMAKE_CUDA_ARCHITECTURES=75 -DCMAKE_CUDA_COMPILER=/usr/local/cuda/bin/nvcc -DSAGUARO_GGML_DIR=<worktree>/third_party/llama.cpp`
   (the setup's getter fetched llama.cpp at the pin `3cf03257f`, 40 MB, gitignored; configure rc=0), then
   `ninja CMakeFiles/strata.dir/src/program/generate.cpp.o`: **rc=0**. Two warnings, both pre-existing at the base and
   outside the edited range (verified against `ec20e9978`): the unused `w` at generate.cpp:17552 (base :17535) and the
   `gguf_split.hpp:41` format-truncation. The CUDA-side compile is the proof the port is inert on CUDA: the block is inside
   `#if defined(SAGUARO_USE_HIP)`, which the CUDA build does not define.
3. **Flipped-guard syntax check of the HIP block** (the house pattern): the block extracted verbatim
   (`sed -n '9634,9650p'`) into `scratch/port-hip-kv-graphs/keep_block_check.cpp` inside a stub lambda context, compiled
   with the build's own flags (`-std=c++20 -Wall -Wextra -g`) — with `-DSAGUARO_USE_HIP` (the block live): **rc=0, zero
   warnings**; without it (the block preprocessed away, the CUDA view): **rc=0**.
4. **Switch semantics pinned by running the compiled check** (pure host logic, no device): unset → keep (rc 0), `=1` → keep
   (rc 0), empty → keep (rc 0), `=0` → hand-back (rc 1) — upstream's `!(e && e[0]=='0')` exactly: only the literal "0"
   restores the hand-back.
5. **`bash -n` on the card script**: OK; the DONE-line awk parsing sanity-checked against a synthetic DONE line
   (64 tok / 800 ms → 80.0 tok/s, drafts 3/5).
6. Not run, and why: no engine binary was run (no GPU here — the cards serve other work); the full `strata` link was not
   built (the change is one self-contained block in one program TU whose object compiles clean — no new symbols, no new
   declarations, nothing for a link to trip on; the house pattern for a one-TU change is the object recompile, as in the
   qfn-windows-nits task); the engine's CPU unit tests do not cover generate.cpp's serve loop (they test the core libraries,
   which the change does not touch). The plan names no test modules; the modules above are the ones the change engages.

## 5. GPU tests left for the manager (none run here — no GPU binary, no engine, no nvidia-smi)

The card batch is **`scratch/port-hip-kv-graphs/run.sh`** (header documents every arm; `EXE=` the built engine, `PACK=` the
pack, `EXTRA_ARGS=` the config's `--expert-cache` / `--expert-profile` and any other args — `--kv-grow` only comes on with
one GPU, an expert cache, an expert profile, no `--batch`/`--vram-elastic`/`--peer-device` and a VMM card, and the script
flags it when the start line is missing). Build the HIP engine first into a NEW dir:
`tools/qfn/build_hip.sh scratch/build-hip-port` (HIP_ARCHS=gfx1201 default). In order:

1. **The crash A/B (#7884), on a ROCm 7.10–7.13 runtime** (the hip-rx6000 / hip-rx9070 packages): the script's scenario is
   the upstream reproduction in our engine's words — `SAGUARO_KV_GROW_INIT=4096`, 3 × (12K-token prompt + 256-token short
   request), engine run direct on `--serve --kv-grow`. Expected: the **keep arm (default) completes all six requests**; the
   **hand-back arm (`SAGUARO_KV_GROW_KEEP=0`) faults after the first long request** ("... an illegal memory access", the
   engine dies mid-scenario) — the bug reproducing. Record the runtime version either way.
2. **If the card's runtime is ≥ 7.16** (the fault does not reproduce there): both arms complete; the arms then differ in the
   "K/V trimmed to ..." lines (hand-back trims, keep never trims — the script prints both counts) and in speed. The keep arm
   is still the one to land (the fix is for the bundled runtimes our packages ship).
3. **Before/after speed**: the short requests' decode tok/s (the script prints each request's figures from the DONE line),
   keep vs hand-back. Upstream's R9700 keep-arm figures: 246 / 233 / 243 tok/s, no loss across cycles. Watch the trade the
   fix makes: after a long context the expert cache permanently holds fewer slots (the experts the K/V took stay out), so a
   short request's decode may read more experts from the RAM tier — that is the accepted cost, bounded by the largest
   context used.
4. **Exactness (the repo's gate)**: `tools/qfn/kl.py` keep vs hand-back (the script prints the exact commands; the env must
   reach the engine through the server's config or environment): the greedy answers / KL must be identical — the port moves
   no arithmetic. A greedy-text A/B through the server (same prompts, both arms, diffed) is the simpler equivalent.
5. **#7882 confirmation (ALREADY-HAVE)**: run the script with `MTP_ARGS="--mtp <dir> --spec 3"` (plus the drafter's pack):
   the DONE lines' draft counters (accepted/offered) must be non-zero — speculation engages on HIP, as §2 concludes from the
   code and the 1.3.2-rc1 benchmark line. (No A/B: nothing changed.)
6. **CUDA regression**: none possible from this change (the block is HIP-only; the CUDA object compiles clean, §4.2) — the
   T4/P40 batches are unaffected; no CUDA card time is owed for this port.

## 6. Open questions

1. **The card's ROCm runtime version** decides whether §5.1's fault arm reproduces (7.10–7.13) or both arms complete
   (≥ 7.16). The manager's box sets this; the script records it either way.
2. **The keep default's cost on the manager's card**: after a long context the expert cache holds fewer slots for the whole
   run (upstream accepted exactly this: "the experts the KV took stay in pinned RAM, bounded by the largest context that was
   used, not by the number of requests"). If §5.3 shows a decode regression on short requests after long contexts that the
   manager will not pay, `SAGUARO_KV_GROW_KEEP=0` is the per-run escape hatch — but it reintroduces the fault on the bundled
   runtimes. A runtime-version gate (keep only on 7.10–7.13) would be a follow-up decision; upstream did not do one, and
   this port stays exact to upstream.
3. **The gfx906 compat build** takes the CUDA branches (`SAGUARO_USE_HIP` undefined there, hip_backend.cmake /
   CMakeLists.txt:74-83), so the fix does not apply to it — consistent with upstream (the fault was reproduced on the
   wave32 RDNA runtimes, not on a wave64 compat layer). If a gfx906 box ever hits the same fault, it would need its own
   gate; nothing in the upstream report suggests one exists.
4. **`sh_stream_on`'s HIP default is a measurement from ROCm 6.4.3** (verify.cpp:297-304). If a future ROCm changes the
   fork's cost on gfx1201, the default could be revisited — orthogonal to this port, but it is the one place where §2's
   ALREADY-HAVE conclusion rests on a measured default rather than a structural guarantee. (Even with the fork on, our
   window graphs stay captured — the #7882 silent-non-speculation shape cannot occur; a fork-on HIP would at worst be
   slower, which is the measurement's subject, not a speculation bug.)
5. **The survey's input files** (REPORT-up-strata-1207.md §7.1): the 172-commit / 1114-PR inputs were the survey's own
   reconstruction; this port read the two cited commits from the object store directly (subjects, dates and diffs verified
   against the survey's descriptions), so the port does not depend on that reconstruction.