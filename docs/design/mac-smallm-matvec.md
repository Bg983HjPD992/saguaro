# mac-smallm-matvec — small-M matvec / split tables on the decode window (design)

Status: **design only, not implemented.** The plan's profile gate (the share of a decode step the small-M matvec
takes on an M2 Max, and the share the split-tables arm can move) and its verification loop (a Mac build + a greedy
on/off run + a KL / top-1 check) need a Mac; this document was written from a Linux worktree where neither can run
and the run brief forbids any GPU work on this host. It follows `PLAN-mac-smallm-matvec.md`: profile first, behind a
switch default OFF until the Mac's own on/off check, **Q4-class quants only (never Q8_0)**, and — because the arm
changes numerics — a KL / top-1 check against the switch-off path rather than greedy-token identity. Every file:line
citation below was read in this tree (branch `saguaro/q1-mac-smallm-matvec`, base `ec20e9978`).

**The plan's reference report is unreachable.** `REPORT-dankattn-metal.md` lives outside this worktree
(`/data/llm/logs/opencode-dev/plans/later/burst-edit/`; the run brief forbids reading outside it) and is absent from
this repo's history (verified: `git log --all --diff-filter=A -- '*REPORT-dankattn*' '*dankattn*'` is empty across
`--all`; no DankAttn in the tree or in `ref/`). The "split tables" arm is therefore **reconstructed** from the plan's
one-line description ("small-M matvec / split tables", "DankAttn survey item 6", "M5-tuned upstream - needs an M2
sweep", "changes numerics", "Q4-class quants only") plus the decode-window sources it names; §3 labels every
reconstructed claim. No DankAttn code is ported, so `NOTICE.md` carries no credit (the plan: "credit in NOTICE if
code is ported").

The plan scopes the Mac work to `engines/qfn/metal` plus the shared `spec/` and `program/` sources it compiles
(`engines/qfn/src/{spec,program}/`, `engines/qfn/include/strata/{spec,program}/`). The small-M matvec is
`engines/qfn/metal`'s — the `gemv`/`moe_gu`/`moe_down` kernels under `kernels/` and their `window.cpp` dispatch — so
the census is confined there; the `spec/`/`program/` sources (speculative decoding, program scheduling) are not
decode-matvec sites, and a switch that had to change one would be a separate item.

## 1. Census: the small-M matvec per decode step today

A "decode step" is one `Window::step` at a window of `T` tokens (`T = 1` for greedy decode; the window is the unit
the plan's "M" counts). The matvec work is three kernel families, all written once over the quant "units" of
`quant.metal` / `units.metal` and all reading their weights through the same per-format decoders:

| family | kernel | what it is | M (the small dimension) |
|---|---|---|---|
| dense projections | `gemv` (`kernels/gemv.metal:24-91`) | `y[t][r] = W[r] . x[t]` for a window of 1..8 tokens — the attention qkv/gate/alpha/beta, `ssm_out`, `attn_output`, the shared expert's gate/up/down, the router, the LM head | `NTOK` = the window's tokens (function constant 0, `gemv.metal:18`); 1 for greedy decode |
| routed gate+up | `moe_gu` (`kernels/moe.metal:214-252`) | per expert group, a block of FFN rows: gate and up read once, applied to every entry of the group, `h = silu(gate) * up` | `NE` = the entries routed to that expert (1..8; 1 for a `T=1` window, `moe.metal:176`) |
| routed down | `moe_down` (`kernels/moe.metal:319-352`) | per expert group, a block of output rows: `ye[entry] = weight * (down . h[entry])` | `NE`, as above |

The dispatch sites (all in `src/engine/window.cpp`):

- `gemv` — `Window::gemv` (`:842-882`), called for every dense projection (`:989-1128`, `:1216`, the head `:1356-1372`).
  The tile is chosen at `:846-868`: `L` (lanes per row), `Rr` (rows per lane), `S` (simdgroups), `K` (the K split).
  `K = 2` only when `n_in >= ZV` (`:847`); the `SAGUARO_METAL_GEMV_NR` arm (`:859-868`) raises `Rr` to 2 for
  multi-token windows with `n_out >= 2048`.
- `moe_gu` / `moe_down` — the MoE block (`:1105-1237`): the router GEMV + `moe_route` (`:1163-1179`), the shared
  expert's three GEMVs (`:1124-1128`), `swiglu_prep` (`:1180-1190`), then `moe_gu` (`:1191-1214`) and `moe_down`
  (`:1218-1227`), both **indirect** (the grid comes from the plan buffer: `:1211-1212`, `:1225-1226`), then
  `moe_combine_sh` (`:1229-1237`). The tile is chosen at `:1152-1160`.

### The tile tables, and the M5 / M4 split the plan's "M2 sweep" is about

The routed tiles are picked per format and per chip layout (`window.cpp:1152-1160`):

- `moe_gu`: trellis (Gyro) `16,2,4`; else `32,1,4` (`:1155`).
- `moe_down`: `Q2_0` `8,1`; else `4,2` — **but on the M4 (no M5 layout) `Q5_1` is `4,1` and `Q8_0` is `8,1`**,
  because `4,2` spills there (`:1156-1160`, citing mac-kern `513fc615`).

`m5_layout()` (`:533-534`) is `coop_k4() ? 1 : 0`, asked once: the M5's `matmul2d` layout. **The M2 Max is not an M5,
so it takes the `m4` branch** — the same branch the M4 tiles were retuned for. The plan's "M5-tuned upstream - needs
an M2 sweep" is exactly this: the tile tables (and any split-table arm built on them) were measured on an M5 Max and
must be re-swept on the M2 Max, whose register file / occupancy differ. The `gemv` tile (`:846-868`) has no M5/M4
branch today; the `moe_down` tile does (`:1158`).

### What the small-M matvec costs, and the share to chase

The decode is memory-bound: the time is the weight traffic, and the routed experts (`moe_gu` + `moe_down`) are the
bulk of it (Qwen4-35B-A3B: `kNE = 256`, `kTopK = 8`, `kFF = 512`, `kN = 2048` — `include/strata/core/compiled_geo.hpp:52-61`;
the M2 Max baselines are 62.0 tok/s UD-IQ3_XXS and 35.9 tok/s UD-Q4_K_XL drafted, `docs/SPEEDS.md`'s Apple M2 Max
row; 54.5-62.4 tok/s drafted, `docs/METAL.md`'s drafting paragraph). The tree's own per-kernel attribution is
`SAGUARO_METAL_KPROF=T` (`window.cpp:384-386`, printed `:1665-1667`): after the 20th cached window it runs each
kernel class's dispatches by themselves and prints the GPU ms and the % of the serialized sum — **this is the gate's
instrument** (§4). The plan expects the whole arm to be worth `<= 3%`; the gate decides whether the measured share
clears that.

Two measured precedents in this tree bound what a table/tile arm can buy on this hardware:

- `SAGUARO_METAL_CTAB` (`window.cpp:83-87`, applied `:1197-1201`, `:2506`): the routed gate/up's i-quant grids read
  from constant memory instead of a threadgroup copy — **bitwise the same values, 3-7% faster on the M5 Max**. This
  is the closest existing analogue to a "split tables" arm (it moves the decode table), and it is *exact*; the plan's
  arm is not, so it is a different lever (§3).
- the `moe_down` M4 retune (`:1156-1160`): a tile change that fixed a 24-36 GB/s spill — i.e. a tile/table choice is
  worth tens of percent on the shapes it rescues, but it changes the lane-sum order and so the numerics
  (`:854`: "The tile changes the order of the lane sums").

## 2. The decode tables the arm would touch

Every GEMV/MoE kernel stages its format's decode table in threadgroup memory once per threadgroup
(`load_tab<F>`, `quant.metal:70`, `:348-404`), because "constant-memory lookups with divergent indices serialise on
Apple GPUs" (`quant.metal:6-8`). The table sizes (`fmt<F>::TAB`, `quant.metal:38-60`):

- `TAB = 1` (no table): `Q2_0`, `Q8_0`, `Q4_0`, `Q5_0`, `Q5_1`, `Q3_K`, `Q4_K`, `Q5_K`, `Q6_K`, `BF16`, `F32`.
- `TAB = 256`: `IQ4_NL`, `IQ4_XS` (the 16-entry IQ4 codebook as half2, `quant.metal:398-404`).
- `TAB = 288..2080`: the IQ2/IQ3 grids + the 128-byte sign table (`quant.metal:40-44`, `:372-396`).
- `TAB = 2048`: the trellis codebook (`quant.metal:58-60`, `:349-355`).

The **Q4-class** formats the plan restricts the arm to are `Q4_0` (2), `Q4_K` (12), `IQ4_NL` (20), `IQ4_XS` (23)
(`quant.metal:13-34`); `Q8_0` (8) is excluded by the plan. Of these, only `IQ4_NL` / `IQ4_XS` carry a table (256
words); `Q4_0` / `Q4_K` decode with no table (`quant.metal:543-553`, `:202-218`). So a "split tables" arm that moves
the *table* only has a table to move on the two IQ4 formats — which is consistent with the plan's "Q4-class only"
and is the first thing the Mac sweep must confirm (§6, open question 2).

## 3. Design: `SAGUARO_METAL_SMALLM` (default OFF) — the split-tables arm, reconstructed

**Reconstruction caveat.** The exact DankAttn item-6 technique is in the unreachable report. What follows is the
design the plan's description implies, built on the sources it names; every claim marked *(recon.)* is an inference,
not a citation. The arm is **not exact** (the plan: "changes numerics, so NOT exact"), so it is gated on a KL /
top-1 check against switch-off, not on greedy-token identity.

- **Scope.** The routed `moe_gu` / `moe_down` and the `gemv` dense projections at small `M` (`NTOK = 1`, and the
  `NE = 1` expert groups a `T=1` window produces), **Q4-class formats only** (`Q4_0`, `Q4_K`, `IQ4_NL`, `IQ4_XS`);
  `Q8_0` and every non-Q4 format keep today's path byte-for-byte. A new function constant (the next free slot after
  23, `quant.metal:74`) selects the arm per pipeline, so the switch-off pipelines are the existing ones unchanged.
- **The arm *(recon.)***. "Split tables" for a small-M matvec reads as splitting the per-unit decode so the small-M
  case stops paying for work the large-M case amortises. Two concrete shapes the sources support, to be settled by
  the Mac sweep:
  1. *Split the K reduction across more simdgroups at small M.* `gemv` already has a `KS` split (`gemv.metal:29-31`,
     `:81-90`) but only engages it for `n_in >= ZV` (`window.cpp:847`). At `M = 1` the row is the only parallelism,
     so a `KS > 1` split trades a fixed-order partial-sum combine (`gemv.metal:81-90`, deterministic) for occupancy.
     This changes the lane-sum order → numerics, matching the plan.
  2. *Split / shrink the IQ4 decode table.* `IQ4_NL` / `IQ4_XS` stage a 256-word half2 codebook (`quant.metal:398-404`);
     a split that loads only the half actually indexed, or reads it from constant memory the way `QUANT_CTAB` does
     (`quant.metal:74-83`), removes the threadgroup copy + barrier at small M where the copy is not amortised.
     Whether this is exact depends on the split; if it reorders the codebook lookup it is not, matching the plan.
- **Why it is not exact.** Both shapes above change the order of the floating-point sums (the lane-sum tree, the
  partial-sum combine, or the codebook lookup), so the outputs differ in the last bits — the plan's "NOT exact". The
  arm is therefore **default OFF** and gated on the KL / top-1 check (§5), with Ken deciding the default.
- **The M2 sweep.** The tile tables are per chip layout (`m5_layout()`, `window.cpp:533-534`); the arm's tiles must
  be swept on the M2 Max (the `m4` branch), not copied from the M5-tuned upstream. The sweep is a Mac activity (§5).

## 4. The profile-gate recipe (no code needed)

The plan's gate is "PROFILE FIRST and stop with a REPORT if the measured share is too small to matter". The tree's
own hooks measure it on the Mac:

- `SAGUARO_METAL_KPROF=T` (`window.cpp:384-386`, `:1665-1667`): per kernel class, the GPU ms and the % of the
  serialized sum — read the `moe_gu` / `moe_down` / `gemv` rows. **This is the share the arm can move.**
- `SAGUARO_METAL_PROFILE=1` (`window.cpp:1670-1685`): per window class, host-before / `run_graph` (GPU, so
  encode/submit/wait) / patch+finish — the wall the share is a fraction of.
- `SAGUARO_METAL_TRACE=1` (`window.cpp:1704-1715`): per-window wall vs GPU + the dispatch count + the top-1/top-2
  margin (the margin is the near-tie signal the KL check leans on).
- Flag correction (the sibling reviews' N2, re-verified here): the engine binary errors on unknown flags
  (`generate.cpp:3562-3568`) — `--bench` is `saguaro.py`'s (`saguaro.py:109`); use the engine's `--tokens-file`
  (`generate.cpp:1043`, `:3182`) or `./saguaro.sh --bench`.

**Gate rule:** if the `moe_gu` + `moe_down` + small-M `gemv` share that the arm can move is under ~3% of the decode
step, **stop** (the plan's rule) and report; at/over, continue to §5.

## 5. The Mac verification plan (the manager's, in order)

1. **Profile gate** (no code): `SAGUARO_METAL_KPROF=T` + `SAGUARO_METAL_PROFILE=1` greedy run on the
   `docs/METAL.md` M2 Max config (Qwen4-35B-A3B, UD-Q4_K_XL — a Q4-class file, the arm's target — experts resident,
   `--mtp`), engine `--tokens-file` or `./saguaro.sh --bench`. Read the `moe_gu`/`moe_down`/`gemv` share. **Under
   ~3% → stop.**
2. **If the gate passes**: the Mac build (`engines/qfn/metal/CMakeLists.txt:11`; CI mirrors it,
   `.github/workflows/macos.yml`), then implement §3 behind `SAGUARO_METAL_SMALLM` (default OFF), Q4-class only, and
   **sweep the tiles on the M2 Max** (the `m4` branch, `window.cpp:1158`) — the plan's "M2 sweep".
3. **Numerics (the plan's check, not greedy identity)**: KL / top-1 of the switch-on logits against switch-off over
   the same corpus (`SAGUARO_METAL_TRACE=1` prints the top-1/top-2 margin per window, `window.cpp:1713-1714`); the
   plan expects the drift `<= 3%` and Ken decides the default from it.
4. **Payoff**: the tok/s A/B on the M2 Max, off vs on; compare against the gate's share.
5. **Fallback**: with the switch off, or on a non-Q4 format, or on `Q8_0`, the path is byte-identical to today's.

## 6. Open questions

1. **The measured share on the M2 Max** — the gate's number; §1 bounds it only by precedent (the ctab arm's 3-7% on
   an M5 Max, the `moe_down` spill retune's tens of percent on its shapes). The plan expects `<= 3%` overall.
2. **Which Q4 format carries the table** — only `IQ4_NL` / `IQ4_XS` have a decode table (`quant.metal:398-404`);
   `Q4_0` / `Q4_K` do not (`quant.metal:543-553`, `:202-218`). If the Mac file is `Q4_K`-class with no table, the
   "split tables" arm has nothing to split and the K-split shape (§3.1) is the only lever — the sweep decides.
3. **The exact DankAttn item-6 technique** — the report is unreachable (§header); §3 is a reconstruction. The Mac
   sweep and the KL check are what settle it; if the reconstruction is wrong, the arm is re-cut from the report when
   it is available inside the worktree.
4. **The M2 Max tile sweep** — the `m4` branch tiles (`window.cpp:1158-1160`) were retuned for the M4; whether the
   M2 Max wants the same or different `moe_gu`/`moe_down`/`gemv` tiles is a measurement, not a read.