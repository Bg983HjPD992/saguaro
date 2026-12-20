# REPORT-mortar-2k-read-gap

**Task** (PLAN-mortar-2k-read-gap.md): 1.4 beta.10 reads 2K prompts 3.4 % slower than v1.3.12 on mortar (RX 9070 XT,
gfx1201); 8K -0.6 %, decode equal. Steps: (1) off-card, list what 1.4 adds per read (not per token) on the HIP prompt
path vs v1.3.12; (2) on the card, time 2K reads 10x per arm and report the per-read fixed cost (ms) and which item it
is; (3) fix if ours and cheap, else report the cause with numbers.

**Outcome.** Step 1 (the off-card analysis) is done and is §2 below, with the path analysis in §1 that re-aims it.
Step 2 needs a GPU, which this run may not use ("the cards serve other work ... leave GPU tests to the manager"); it is
delegated in §5 with the command and the figures to record. No code was changed - §2/§3 found no confirmed cheap
regression on the measured path - so no build, no CPU test and no HIP syntax check was owed (§6). This run is therefore
**not** blocked on a missing tool/file/access/decision; the only thing it cannot do here is the GPU measurement, which
the instructions assign to the manager.

---

## 1. What the gate's 2K/8K read numbers actually measure (path analysis)

The P3 G3 gap is `tools/maya_bench.py`'s prompt-read arms. The chain, end to end:

- G3 (`tools/gate/g3.py`) -> `tools/maya_golden.py`'s `bench_command` ->
  `saguaro.py --config <cfg> --bench --compare <ref> [--bench-rounds N]`.
- `saguaro.py --bench` -> `maya_bench.run_session` (`saguaro.py:8556`).
- `run_session` measures every 2K/8K read with `s.gen(slices[k], 1)` (`tools/maya_bench.py:965`) - **max_new = 1**.
- `Session.gen` (`tools/maya_bench.py:775`): `if self.batch and n_new > 1: return self.gen_batch(...)`, else the plain
  `GEN` line. With `n_new = 1` the `and n_new > 1` is false, so a read takes the **plain `GEN 1`** path.
- The engine's `GEN` handling (`engines/qfn/src/program/generate.cpp:25173`) refuses only `max_new > 1`; `GEN 1` is
  accepted and read **in the main context** - kept deliberately "for the measurement tools' prompt reads"
  (`generate.cpp:25168-25177`, PLAN-solo-loop-removal / PLAN-p3-delete-solo-session).
- The read figure is `prompt_speed = (prompt - reused) / prompt_ms * 1000` (`tools/maya_bench.py:132-134`), where
  `prompt_ms` is the engine's own read time: `Clock::now() - r0` at `generate.cpp:28119` (`r0` stamped at
  `generate.cpp:25498`, before the read).

**Consequence - the key correction.** The measured 2K/8K read path is the **main-context `GEN 1` prompt read**, NOT the
batch / `BGEN` slot path. The plan's batch-path suspects - the serve pump/BPLACE path, the priority/BRA checks,
admission - are exercised by **decode** (`n_new = 256` -> `gen_batch` -> `BGEN`), not by the read arms. The decode arm
is equal (134.7 = 134.7), which is consistent with the batch path being healthy; the regression is on the main-context
read path the read arms use.

Two controls that make the comparison apples-to-apples (so the path finding holds for both arms alike):

- `--compare` rebuilds only the **engine** from the ref; the harness (`saguaro.py` / `maya_bench.py`) is the current
  tree's for both arms (`maya_golden.bench_command` uses `root / "saguaro.py"`). The `GEN 1` read path is identical for
  beta.10 and v1.3.12.
- `serve/server.py`'s `engine_args` (which `maya_bench.start_command` uses to start each engine) is **byte-identical**
  between v1.3.12 and HEAD (10 lines, 0 diff), so no engine flag default changed under either arm.

## 2. Step 1 - what 1.4 adds per read on the measured (`GEN 1`) path

Diffed the `GEN 1` per-read setup (line parse -> `r0` -> VRAM fit) and each shared suspect, v1.3.12 vs HEAD
(`scratch/gen1_setup.diff` and the greps behind it):

| item | v1.3.12 | HEAD (1.4) | per-read cost |
|---|---|---|---|
| `rank=N` key parse | absent | parsed, `[[maybe_unused]]` (`generate.cpp:25263`) | trivial, unused for `GEN 1` |
| `admit_slot`/`admit_give` block | present (scans the admitted slot's checkpoints) | **removed** | **less** work, not more |
| VRAM fit before the read | `solo_vram_fit` (v1.3.12 `generate.cpp:18034`) | `main_vram_fit` (`generate.cpp:17096`, p3-delete-solo-session `a1e5c040e`) | **same cost** - a rename/rework; both loop the participants and call the host-side `session_vram_fit`, and the expensive give/reclaim path runs only on a shortfall (not on a roomy card) |
| protocol line output | `std::printf` + `std::fflush` | `protocol_printf` (p1-stdout-swap `28a892aef`): one `write(2)`, no lock, no stdio buffering (`protocol_out.hpp:109`) | same or cheaper |
| mrope position rebuild + `device_sync` + upload | present | present, guarded by `geni \|\| !mrope_identity` (`generate.cpp:25327`); `mrope_identity` starts `true` (`generate.cpp:15745`) and stays true for text reads | **skipped** for the bench's text reads |
| pressure sampler | - | `PressureMonitor`/`fmonitor` (`generate.cpp:17430`) | a **background thread** posting asks drained by `park_tick`/`foreign_host_tick`; not a per-read op on the serve thread (at worst lock contention, which is variable, not fixed) |
| device syncs | 75 `device_sync()`, 25 stream syncs | 63 `device_sync()`, 24 stream syncs | **down** |
| `--prefill-head-alias` workspace rebuild | present | present | pre-existing; no-op when the alias is off |
| elastic K/V `kvg_ensure` | present | present | pre-existing; no-op when the K/V is already large enough |
| `server.py` `engine_args` | - | byte-identical | no flag default changed |

The session-dir / conversation-cache matching on the read path (`conversations.best`, `sdir->best_tokens`,
`generate.cpp:25714-25747`) is host-side and a no-op for a fresh read (nothing reused, `resume = 0`).

**Net.** The `GEN 1` per-read setup carries **no new expensive operation** in 1.4. A fixed per-read cost - if the card
confirms one (§4) - is therefore **not** in the request setup; it sits in the **read loop's chunking / K/V backing** or
in **shared prefill / kernel / memory code**, which an off-card diff cannot rank without a measurement. The strongest
remaining candidates to instrument there, in order: the K/V backing at the start of the read (P124e "grow ahead of
need, once, at the start of the read" - a per-read device grow if the main session's cells were given back while it was
idle between reads), the prefill pipeline start, the first verify-window capture, and any VMM map/unmap the read does.

## 3. Step 3 - fix or report

**No code was changed.** The plan gates a fix on "ours and cheap"; §2 found no confirmed cheap regression on the
measured path (the setup is unchanged, and the plan's batch suspects are off it - §1). A speculative edit to the prompt
path with no card-confirmed cause would be unverifiable in this run and risky to the hot path, so this report takes the
plan's "else REPORT the cause" branch: the cause is narrowed to the regions in §2's last paragraph, and the measurement
that pins it is delegated in §5.

For completeness, what the **batch** path (decode / a server-driven request) adds per read in 1.4, in case the manager's
step-2 run drives that path instead: engine-side placement `conv_place` + the `BPLACE` report
(`engines/qfn/include/strata/serve/admission_parse.hpp:313`, new in 1.4 via p5-conv-identity `ffeff647d`; v1.3.12 placed
the slot server-side in `qfn_engine.py`'s `pick_slot` and emitted no `BPLACE`). It is host-side (per-slot views,
`ci::decide`, a conv-table note, one `BPLACE` line + one stderr line) and likely sub-millisecond - but it is new
per-read work the batch path now does, and it is **not** on the `GEN 1` read path the gate scores.

## 4. Fixed-cost arithmetic (from the P3 G3 numbers in the plan)

- 2K: 2679 -> 2587 tok/s  =>  read 764.5 -> 791.6 ms  =>  **+27 ms**.
- 8K: 4562 -> 4534 tok/s  =>  read 1795.7 -> 1806.8 ms  =>  **+11 ms**.
- The deltas are not equal, so it is not a perfectly constant additive cost on these two medians; they are consistent
  with a **~15-25 ms fixed per-read cost**, most visible at 2K (the 8K figure is noisier, and beta.10's true per-token
  read speed is marginally up). The card's 10x-per-arm run (§5) settles the number and the spread.

## 5. Step 2 - card measurement (delegated to the manager; no GPU in this run)

This run may not touch a GPU. On mortar, under the plan's protocol (CLAIM in /tmp/gpu-status, unload :8080 only if
loaded, own copy on :8091+, own paths, ONE load, toggles where they exist):

- Reproduce the gap / read the fixed cost with the standard harness (the G3 form that produced the cited numbers):
  - `python3 saguaro.py --config <mortar-cfg> --bench --compare v1.3.12 --bench-rounds <N>`, or
  - `python3 tools/gate/run.py --gate G3 --host mortar --config <mortar-cfg> --g3-baseline v1.3.12 --g3-rounds <N>`.
- For a clean fixed-cost figure, **time 2K reads 10x per arm** and collect the engine's own per-read `read_ms` - the
  `RDONE rid=... ms=` / `PP ... read_ms=` / `DONE` field-3 figures - then take the 2K-vs-8K difference / the intercept.
- To localise inside the read, A/B the §2 candidates (K/V backing per read, prefill pipeline start, first-window
  capture, VMM mapping). The engine's `SAGUARO_TRACE` request breakdown (`generate.cpp:29007`, "prompt = before the
  read + lend + batched + ...") fires only when `--batch` is off; with batch on, the per-chunk `PP`/`RDONE` figures and
  the K/V backing lines are the instruments.
- One extra run worth doing: drive the **server / `BGEN`** path (the batch suspects of §3) to see whether the regression
  is main-context-only or also on the batch path - this disambiguates §1's finding and the plan's suspect list.

## 6. Tests run

- **None owed.** No code changed, so there was nothing to build, no CPU test module to run, and no HIP syntax check
  (`tools/hip_syntax_check.py`) - that check is the verification for a C++/HIP change, and this run changed none. (The
  tool is runnable here per the brief; it was simply not required by a zero-code-change outcome.)
- This was a CPU-only, read-only investigation: no GPU, no engine run, no `nvidia-smi`, nothing outside the worktree.

## 7. Files

- `REPORT-mortar-2k-read-gap.md` - this file (committed with `git add -f`, the house way for branch reports).
- No source, config, test or generated file was modified.
- Analysis scratch (gitignored, deliberately not committed): `scratch/v1312_generate.cpp`, `scratch/v1312_server.py`,
  `scratch/head_gen1_setup.txt`, `scratch/v1312_gen1_setup.txt`, `scratch/gen1_setup.diff`, `scratch/head_adm_run.txt`,
  `scratch/v1312_adm_run.txt`, `scratch/adm_run.diff`, `scratch/v1312_engine_args.txt`, `scratch/head_engine_args.txt`,
  `scratch/engine_args.diff`.

## 8. Open questions

1. **Which item is the fixed per-read cost?** Needs the card (§5). Code analysis rules out the `GEN 1` request setup and
   the plan's batch suspects on the measured path; the read loop / shared code are unranked without a measurement.
2. **Is the regression main-context-only, or also on the server-driven batch path?** §1 shows the gate scores the
   main-context `GEN 1` read while the plan's suspects are batch-path; one server-driven `BGEN` read run disambiguates.
3. **Is the ~15-25 ms fixed cost real, or 2K measurement noise?** The 2K (+27 ms) and 8K (+11 ms) deltas are not equal;
   the 10x-per-arm card run settles it.
4. **Should the plan's suspect list be re-aimed** at the main-context read path (read-loop chunking, K/V backing,
   prefill start) rather than the batch path, given §1?