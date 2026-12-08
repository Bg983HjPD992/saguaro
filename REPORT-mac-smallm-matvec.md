# REPORT-mac-smallm-matvec — the small-M matvec / split-tables task

Task: `PLAN-mac-smallm-matvec.md` — profile first (the share of a decode step the small-M matvec takes on the M2 Max,
and the share the split-tables arm can move; stop with a REPORT if it is too small to matter, expected `<= 3%`), then
small-M matvec / split tables (DankAttn survey item 6, M5-tuned upstream, needs an M2 sweep), **behind a switch
default OFF**, **Q4-class quants only (never Q8_0)**, and — because the arm changes numerics — a **KL / top-1 check
against switch-off plus the speed** (not greedy-token identity); Ken decides the default; commit this report.

## What changed

- **`docs/design/mac-smallm-matvec.md`** (new, committed `1e5dcec8d`): the small-M matvec census with file:line
  citations read in this tree, the decode-table inventory, the `SAGUARO_METAL_SMALLM` (default OFF) split-tables
  design **reconstructed** from the plan's description (the DankAttn report is unreachable — below), the Q4-class /
  never-Q8_0 restriction, the profile-gate recipe on the existing `SAGUARO_METAL_KPROF` hook, and the Mac
  verification plan.
- **No engine code changed.** No test modules were run — the plan names none, and nothing in the Metal tree builds or
  runs on this Linux host (below).

## Why no code this run

The plan's own gate and verification loop cannot run here, and the run brief forbids GPU work on this host:

- The host is Linux; `engines/qfn/metal` refuses to configure off macOS (`engines/qfn/metal/CMakeLists.txt:18-20`),
  `mtl_rt.mm` is Objective-C++ and the MSL compiles at run time — none of it builds here. No code changed this run,
  so nothing needed building.
- The plan profiles on an M2 Max and verifies with a Mac build + a KL / top-1 check + a tok/s A/B; none of that is
  possible here. The plan says "the Metal build + an on/off run on the Mac are fine (it is the Mac's own GPU); the
  manager does no Mac runs" — this run's brief takes precedence (no GPU on this host; GPU tests go to the manager),
  so the Mac runs are listed below for whoever holds an M2 Max.
- **The plan's reference report is unreachable**: `REPORT-dankattn-metal.md` lives outside this worktree
  (`/data/llm/logs/opencode-dev/plans/later/burst-edit/`; the run brief forbids reading outside it) and is absent
  from this repo's history (verified: `git log --all --diff-filter=A -- '*REPORT-dankattn*' '*dankattn*'` is empty
  across `--all`; no DankAttn in the tree or in `ref/`). The split-tables arm is therefore reconstructed from the
  plan's one-line description plus the decode-window sources it names; the design doc labels every reconstructed
  claim and lists the open questions. No DankAttn code is ported, so `NOTICE.md` carries no credit (the plan: "credit
  in NOTICE if code is ported").
- The plan's profile-first rule is the deciding one: the gate is unresolvable on this host, and the census (§1 of the
  design) bounds the arm only by precedent — the closest existing analogue, `SAGUARO_METAL_CTAB`, is 3-7% on an M5
  Max and is *exact*, while the plan's arm is not — so the measurement decides, and it can only be made on the Mac.
  The sibling tasks under the same constraints (mac-mtl4-encode → `docs/design/mac-mtl4-encode.md`, `09553a6b2`;
  mac-spec-syncs → `docs/design/mac-spec-fuse.md`, `8e01b8f06`) delivered census + design + recipe from this
  situation; their reviews endorsed it as matching the plan's profile-first gate.

## What the census found (the substance the plan asked for)

- The small-M matvec is three kernel families, all memory-bound weight reads: `gemv` (the dense projections —
  attention qkv/gate/alpha/beta, `ssm_out`, `attn_output`, the shared expert, the router, the LM head; `M = NTOK`,
  1 for greedy decode, `kernels/gemv.metal:24-91`), `moe_gu` and `moe_down` (the routed experts; `M = NE`, the
  entries a group routes, 1 for a `T=1` window, `kernels/moe.metal:214-252`, `:319-352`). Dispatch sites:
  `Window::gemv` (`window.cpp:842-882`) and the MoE block (`:1105-1237`, `moe_gu`/`moe_down` indirect at
  `:1211-1212`, `:1225-1226`). The routed experts are the bulk of a Qwen4-35B-A3B decode (`kNE = 256`, `kTopK = 8`,
  `kFF = 512`, `kN = 2048` — `include/strata/core/compiled_geo.hpp:52-61`).
- **The plan's "M2 sweep" is the tile tables.** They are picked per chip layout: `m5_layout()` (`window.cpp:533-534`)
  is the M5's `matmul2d` layout, and the `moe_down` tile already branches on it — on the M4 (no M5 layout) `Q5_1` is
  `4,1` and `Q8_0` is `8,1` because `4,2` spills (`:1156-1160`, citing mac-kern `513fc615`). **The M2 Max is not an
  M5, so it takes the `m4` branch**; the M5-tuned upstream tiles must be re-swept there. The `gemv` tile
  (`:846-868`) has no M5/M4 branch today.
- **The decode tables the arm would touch** (`load_tab<F>`, `quant.metal:70`, `:348-404`): of the Q4-class formats
  the plan allows, only `IQ4_NL` / `IQ4_XS` carry a table (256-word half2 codebook, `quant.metal:398-404`); `Q4_0` /
  `Q4_K` decode with no table (`quant.metal:543-553`, `:202-218`). `Q8_0` is excluded by the plan. So a "split
  tables" arm that moves the *table* only has a table to move on the two IQ4 formats — the Mac sweep must confirm
  which the file actually uses (open question 2).
- **The closest existing analogue is `SAGUARO_METAL_CTAB`** (`window.cpp:83-87`, applied `:1197-1201`, `:2506`): the
  routed gate/up's i-quant grids from constant memory — bitwise the same values, 3-7% faster on an M5 Max. It is
  *exact*; the plan's arm is not, so it is a different lever (the design's §3 reconstructs two not-exact shapes: a
  small-M K-split, and a split/shrunk IQ4 table).
- **The gate is a no-code measurement**: `SAGUARO_METAL_KPROF=T` (`window.cpp:384-386`, printed `:1665-1667`)
  attributes the GPU ms and the % per kernel class — read the `moe_gu`/`moe_down`/`gemv` rows;
  `SAGUARO_METAL_PROFILE=1` (`:1670-1685`) gives the wall the share is a fraction of; `SAGUARO_METAL_TRACE=1`
  (`:1704-1715`) adds the per-window wall vs GPU and the top-1/top-2 margin (the near-tie signal the KL check leans
  on). Flag correction (the sibling reviews' N2, re-verified here): the engine binary errors on unknown flags
  (`generate.cpp:3562-3568`) — `--bench` is `saguaro.py`'s (`saguaro.py:109`); use the engine's `--tokens-file`
  (`generate.cpp:1043`, `:3182`) or `./saguaro.sh --bench`.
- Baselines for the A/B: the M2 Max 32 GB row of `docs/SPEEDS.md` (62.0 tok/s UD-IQ3_XXS; 35.9 tok/s UD-Q4_K_XL
  drafted) and `docs/METAL.md`'s drafting paragraph (54.5-62.4 tok/s drafted). The plan's target file is Q4-class
  (UD-Q4_K_XL), the arm's scope.

## Files

- `docs/design/mac-smallm-matvec.md` — committed (`1e5dcec8d`), named path, nothing else staged.
- `REPORT-mac-smallm-matvec.md` — this file. The plan says "never commit REPORT/PLAN files"; the run brief says
  commit the REPORT. Followed the brief, force-added past the shared `info/exclude` (which names both this report and
  the plan, `:744-745`, verified via `git check-ignore -v`), the house pattern for task reports.
  `PLAN-mac-smallm-matvec.md` itself stays uncommitted.

## Tests run and results

None. The plan names no test modules, and no Metal target builds on this host. What was verified instead:

- Every file:line citation in the design doc was read and re-checked in this tree (branch
  `saguaro/q1-mac-smallm-matvec`, base `ec20e9978`) — including the `gemv` kernel and its `KS` split
  (`gemv.metal:24-91`, `:29-31`, `:81-90`), `moe_gu`/`moe_down` (`moe.metal:214-252`, `:319-352`), the `gemv`
  dispatch and tile (`window.cpp:842-882`, `:846-868`), the MoE block and its tiles (`:1105-1237`, `:1152-1160`),
  `m5_layout()` (`:533-534`), `metal_ctab()` (`:83-87`, `:1197-1201`, `:2506`), the profile/trace/kprof hooks
  (`:384-386`, `:1665-1685`, `:1704-1715`), the format tables (`quant.metal:38-60`, `:348-404`, `:398-404`,
  `:543-553`, `:202-218`), the geometry (`compiled_geo.hpp:52-61`), the build refusal (`CMakeLists.txt:18-20`) and
  the flags (`generate.cpp:1043`, `:3182`, `:3562-3568`; `saguaro.py:109`), the baselines (`docs/SPEEDS.md`,
  `docs/METAL.md`).
- The DankAttn absence was verified, not assumed: `git log --all --diff-filter=A -- '*REPORT-dankattn*' '*dankattn*'`
  is empty across `--all`, and there is no DankAttn in the tree or in `ref/`.
- No GPU anything: no CUDA/HIP test binary, no engine, no nvidia-smi. No path outside the worktree was read, listed
  or written — the plan's reference report was left unread under the brief, and the shared exclude file's line
  numbers came from `git check-ignore`'s own output.

## GPU/Mac tests left to the manager (in order)

1. **Profile gate** (no code needed): `SAGUARO_METAL_KPROF=T` + `SAGUARO_METAL_PROFILE=1` greedy run on the
   `docs/METAL.md` M2 Max config (Qwen4-35B-A3B, **UD-Q4_K_XL** — the arm's Q4-class target — experts resident,
   `--mtp`), engine `--tokens-file` or `./saguaro.sh --bench` (not `--bench` on the engine binary). Read the
   `moe_gu`/`moe_down`/`gemv` share from `window.cpp:1665-1667`'s lines. **Under ~3% → stop** (the plan's rule);
   at/over → continue.
2. **If the gate passes**: the Mac build (`engines/qfn/metal/CMakeLists.txt:11`; CI mirrors it,
   `.github/workflows/macos.yml`); implement the design behind `SAGUARO_METAL_SMALLM` (default OFF), Q4-class only,
   and **sweep the tiles on the M2 Max** (the `m4` branch, `window.cpp:1158`) — the plan's "M2 sweep".
3. **Numerics (the plan's check, not greedy identity)**: KL / top-1 of the switch-on logits against switch-off over
   the same corpus (`SAGUARO_METAL_TRACE=1` prints the top-1/top-2 margin per window, `window.cpp:1713-1714`); the
   plan expects the drift `<= 3%` and Ken decides the default from it.
4. **Payoff**: the tok/s A/B on the M2 Max, off vs on; compare against the gate's share.
5. **Fallback**: with the switch off, or on a non-Q4 format, or on `Q8_0`, the path is byte-identical to today's.

No CUDA/HIP tests are affected — no code changed, so no Linux-GPU regression is possible.

## Open questions

1. **The measured share on the M2 Max** — the gate's number; the census bounds it only by precedent (the ctab arm's
   3-7% on an M5 Max, the `moe_down` spill retune's tens of percent on its shapes). The plan expects `<= 3%`
   overall; the gate decides.
2. **Which Q4 format the file uses** — only `IQ4_NL` / `IQ4_XS` carry a decode table (`quant.metal:398-404`);
   `Q4_0` / `Q4_K` do not (`quant.metal:543-553`, `:202-218`). If the Mac file is `Q4_K`-class with no table, the
   "split tables" arm has nothing to split and the small-M K-split shape (design §3.1) is the only lever — the sweep
   decides.
3. **The exact DankAttn item-6 technique** — the report is unreachable; the design's §3 is a reconstruction. The Mac
   sweep and the KL check are what settle it; if the reconstruction is wrong, the arm is re-cut from the report when
   it is available inside the worktree.
4. **The M2 Max tile sweep** — the `m4` branch tiles (`window.cpp:1158-1160`) were retuned for the M4; whether the
   M2 Max wants the same or different `moe_gu`/`moe_down`/`gemv` tiles is a measurement, not a read.