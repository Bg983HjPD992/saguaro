# REPORT-port-poly-looped-sidecar — Looped Qwen4 sidecar (`dbfda7b9d`): EVALUATE, no port

Task: `PLAN-port-poly-looped-sidecar.md` (EVALUATE only). Source: `REPORT-up-poly-1207.md` top-10
item 10 (`dbfda7b9d`, "[Engine] Add opt-in Looped Qwen4 sidecar support in strata-poly"). Base:
`saguaro/dev` @ `ec20e9978` (VERSION 1.3.5-dev). Role: coder. Date: 2026-12-08.

## 0. Verdict — answer the evaluate question first, then stop

The survey report marks item 10 **"evaluate"** with the condition **"port only if it holds"**
(`REPORT-up-poly-1207.md:181-189`: "Evaluate first (S, 2-4 h: read `docs/research/looped_qwen4_rfc.md`,
reproduce the scorecard); port only if it holds (L, 40-80 h). Verify the reference repo's license
before any port (Q3)"). Per the plan ("If the report marks it 'evaluate' or conditional, answer that
first in a REPORT and stop if it does not apply"), this report answers that question.

**The sidecar is a viable candidate but does NOT apply as a port here.** Two independent reasons:

1. **The "holds" gate is a GPU task I cannot run.** The report's gate is reproducing the author
   scorecard (LiveCodeBench / AIME) on our hardware. That needs a card and the eval harness; the run
   forbids GPU use. The gate is therefore not closed, and the plan's "port only if it holds" is not met.
2. **The port is an L-sized *redesign*, not a clean port.** The sidecar is welded into PolyStrata's
   `Qwen4` class and its monolithic NHD cache; our tree's KV is the cell/page QSA arena (the same
   finding the BasinKV port recorded). See §3.

**No code changed, no build, no switch, no card script** — there is no ported change with an on/off
switch to grade, so the plan's per-host-class card rule (exactness + speed on vs off) has nothing to
run. The manager's owed GPU test (the scorecard reproduction) is listed in §5. This is the same shape
as the defect-audit task (`ff2e8b2b7`: "nothing to port … no code changed … no card script").

## 1. What the sidecar is (from the RFC, `docs/research/looped_qwen4_rfc.md` @ `dbfda7b9d`)

An **opt-in loop-pass sidecar** for our flagship `Qwen4-35B-A3B` (GGUF arch `qwen4exp`, the arch our
QFN engine already runs — `engines/qfn/include/strata/artifact/model_family.hpp:22`,
`docs/MODELS.md:366-426`). It is **not a new model**: the base weights are frozen; a small adapter
adds recurrence.

- **Loop topology:** only the middle 16 layers (**Core `L12..L27`**, 4 × `[3 GDN + 1 QSA]`
  macro-blocks) loop for `T = 2` or `T = 3` passes; **Prelude `L0..L11`** (incl. the 3-gram PLE
  lookup) and **Coda `L28..L39`** run once per token.
- **Cross-pass bridges:** `HCWorkspaceEntry` before `L12` + 4 × `HCCrossPassMixer` before
  `L15/19/23/27`. The released `ckpt_best` has **zero active layer LoRA weights** (pure recurrence),
  leaving only the 4-stream bridges: **36 tensors, 11,747,328 params, 22.81 MiB** (`sushi/default_t3`).
- **Author scorecard** (`T=3` vs stock `T=1`, 8 suites / 681 problems, `Qwen4-35B-A3B-FP8`):
  LiveCodeBench v6 **48.33% → 66.67%** (+18.33 pp), LCB Hard 18.18% → 30.30%, AIME 2024
  **86.67% → 93.33%** (+6.67 pp), AIME 2025 86.67% → 90.00% (−13.9% tokens), BFCL 90.00% → 93.33%,
  zero regressions across the 8-suite scorecard.
- **VRAM delta at `T=3`:** +22.81 MiB adapter + ~50.25 MiB extra GDN states + **+80% KV cache**
  (18 QSA cache slots vs 10) + 0 B base-weight duplication.
- **Default path** (`--loop-adapter` omitted): `loop_n_pass_ == 1`, byte-identical to main.
- **Upstream validation** (RFC §4): 10 Qwen4 GPU kernel + loader suites passed on an RTX 4070 Laptop
  (`sm_89`), real-HF-weights parity `entry_diff = mixer_diff = 1.19e-07`; **end-to-end generation was
  NOT run** (no Qwen4 GGUF on the 8 GB laptop), and **HIP/Metal were not compiled** (inspection only).

## 2. License — Q3 is closed, everything is MIT

The survey left the reference repo's license unconfirmed (open question Q3). Verified via the public
GitHub / Hugging Face APIs (the one network operation, disclosed; no local path outside the worktree
was read or written):

| Artifact | License | Evidence |
| --- | --- | --- |
| PolyStrata sidecar `dbfda7b9d` | **MIT** | PolyStrata is MIT (`REPORT-up-poly-1207.md:41-45`) |
| Adapter weights `sliderforthewin/Looped-Qwen4-35B-A3B` | **MIT** | HF `cardData.license = mit`, tag `license:mit` |
| Reference repo `jasontitus/loopedqwen-next` | **MIT** | `api.github.com/.../license` → `spdx_id: MIT`; `LICENSE` = "MIT License, Copyright (c) 2026 Jason Titus" |

So the sidecar is **fully MIT and portable with NOTICE credit** — no license blocker, and nothing had
to be downgraded to "ideas only". Q3 is answered. (A port would still add the house credit: a
`NOTICE.md` entry + the file header, as X13 did — `NOTICE.md` on dev does not yet credit PolyStrata,
`REPORT-up-poly-1207.md:42-45`.)

## 3. Landing site — the decisive factor: a redesign, not a port

The sidecar is deeply integrated into PolyStrata's `Qwen4` class (`engine/src/poly/qwen4.cpp/hpp`,
+807/−253 and +121 lines in the commit):

- It splits the mutable per-layer cache/state out of `Block` into **`CacheSlot`** (`slots_[(il, pass)]`),
  giving every extra core pass an isolated GDN `past`/`s`, QSA KV cache + `idx_raw_ring`/`idx_pool`/
  `extra_off`, BasinKV, `--kv-resident`, `--batch`, speculative snapshots and conversation checkpoints
  — with 0 duplicated base weights.
- It implements the loop topology via `next_layer()`, `current_pass()`, `reads_by_layer()`,
  `tail_by_rows()`, `carry_rows()`, `carry_at()`, `carried()`, `save_run()`, `head_key()`, `tail_key()`.
- Temporary bridge buffers alias the disjoint GDN/attention scratch arena (0 extra scratch VRAM).

**Our tree has no `Qwen4` class.** The model handling lives in `engines/qfn/src/program/generate.cpp`
and `engines/qfn/src/core/layer.cpp`, and the KV is a **cell/page QSA arena**, not upstream's
monolithic NHD cache:

- `QsaState::k_pool` is `[page][kv_head][page_size][head_dim]` fp16
  (`engines/qfn/include/strata/core/layer.hpp:217`), with an INT8 variant and a host tier
  (`KvHostPools`/`KvStreamMap`, `layer.hpp:219-221`);
- the indexer state is a ring, `idx_pooled` `(max_cells/idx_block + 2, idx_dim)` (`layer.hpp:265-269`);
- `page_size = 4` cells per page (`engines/qfn/src/core/layer.cpp:702`).

This is exactly the divergence the BasinKV port recorded ("this tree's KV is the cell/page QSA arena,
not upstream's monolithic NHD cache, so the wiring is the report's own L-sized redesign",
`a39c35dd3`). Giving each extra core pass an isolated cache slot over *our* arena — and threading the
Prelude/Core/Coda topology through *our* `generate.cpp`/`layer.cpp` layer loop — is a redesign, which
is the report's own **L, 40-80 h** estimate. The genuinely reusable pieces (MIT, could ride a future
port as-is) are the zero-dependency sidecar loader (`qwen4_loop.hpp`, 678 lines: JSON + safetensors,
folds `1+w` norms and `tanh` gates, transposes BF16 for `Engine::lin()`, rejects non-zero layer LoRAs)
and the 4 portable CUDA/HIP kernels (`q4_loop_entry_prep`, `q4_loop_entry_combine`,
`q4_loop_mixer_combine`, `q4_loop_cd_hidden`). But the cache/layer integration is the work, and it is
a redesign.

## 4. The "port only if it holds" gate

The report's gate is the scorecard reproduction. Two things it would have to settle before the L-sized
redesign is worth committing:

- **Does the gain survive our quant and our engine?** The scorecard is on `Qwen4-35B-A3B-FP8`; we run
  the UD ladder (UD-Q4_K_XL default, `docs/MODELS.md:42`) and our own QSA/GDN/MTP path. The +18 pp LCB
  figure is the author's, on their stack, and their own end-to-end generation was never run (RFC §4).
- **Is the +80% KV cache affordable on our fleet?** At `T=3` the sidecar needs 18 QSA cache slots vs
  10. On a 16 GB card that is the binding constraint (the same VRAM-headroom question BasinKV targets).

Neither can be answered without a card. So the gate stays open, and per the plan the port does not
proceed.

## 5. The manager's owed GPU tests (never run here — no GPU, no engine, no `nvidia-smi`)

If — and only if — the manager decides to pursue the port, the survey's §5 P10 line is the owed card
work (`REPORT-up-poly-1207.md:385`): **"reproduce the author scorecard (LCB/AIME) before any port;
then full eval."** Concretely, on a card window:

1. **Scorecard reproduction (the gate):** run `Qwen4-35B-A3B` with the sidecar at `T=3` vs stock
   `T=1` on LiveCodeBench v6 + AIME 2024/2025 (+ BFCL), on our quant, and compare to the author's
   48.33→66.67 / 86.67→93.33. This is the "holds" decision.
2. **If it holds, the port's own card gate** (after the L-sized redesign lands): exactness/KL of the
   looped path vs the stock path, and decode tok/s on vs off, per host class.

**Host classes the change would touch** (the plan's 12-07 rule), for the record — the sidecar is
**CUDA + HIP only**; upstream refuses it on Metal (`engine.cpp`: "--loop-adapter is currently supported
on CUDA and HIP builds" under `STRATA_GPU_METAL`, and RFC §4 did not compile HIP/Metal):

- **T4 `sm_75` (CUDA): APPLIES.**
- **RX 9070 XT `gfx1201` (HIP): APPLIES** (the survey's flagship card; the +80% KV question is sharpest here).
- **P40 `sm_61` (CUDA): APPLIES** to a single-P40 Qwen4 build (Pascal; `docs/MODELS.md:42` measures 2× P40).
- **Mac Metal: NOT APPLICABLE** — the sidecar is CUDA/HIP only; Metal is refused upstream.

No card script is written for this task: the plan's card rule grades a ported change's exactness and
speed on vs off, and there is no ported change and no switch. (The scorecard reproduction above is a
future, port-contingent task, not a `run.sh` this tree can execute today.)

## 6. What I did / did not do

**Did (all desk work, inside the worktree):**

- Recovered the survey report from this repo's git history — the plan's `/data/llm/saguaro-q1-up-poly-1207`
  path is outside the worktree and off-limits — `git show e197463d2:REPORT-up-poly-1207.md` into
  `scratch/port-poly-looped-sidecar/` (gitignored), and read top-10 item 10.
- Read the upstream commit `dbfda7b9d` from the object DB (`git cat-file -t` = commit): the RFC
  (`docs/research/looped_qwen4_rfc.md`, 90 lines), the sidecar loader (`qwen4_loop.hpp`, 678 lines),
  the kernels header, and the `engine/qwen4` diff (2073 lines) — all extracted to `scratch/`.
- Assessed the landing site against our tree (`layer.hpp`/`layer.cpp`/`generate.cpp`, `model_family.hpp`).
- Verified the license (Q3) via the public GitHub / Hugging Face APIs — **the one network operation,
  disclosed**; no local path outside the worktree was read, listed or written.

**Did not:** no code changed, no build (nothing to build), no test module run (the plan names none for
an evaluate-only item), no switch, no card script, no GPU/engine/`nvidia-smi`. `serve/qfn_engine.py`
untouched (no `engines/qfn` change; the generated-file rule not engaged). `saguaro.py`/`VERSION`/
`CHANGELOG` untouched.

## 7. Open questions

1. **The scorecard reproduction (the gate).** Does the +18 pp LCB / +6.7 pp AIME gain survive our
   quant and our engine on a card? This is the manager's call and the precondition for any port.
2. **The +80% KV cache on our fleet.** At `T=3` the sidecar needs 18 QSA cache slots vs 10; is that
   affordable on a 16 GB card (the binding constraint), or does it force a smaller `T` / a BasinKV-style
   offload? (Interacts with the BasinKV item, P3.)
3. **Appetite for the L-sized redesign.** Even if the scorecard holds, the port is a 40-80 h redesign
   of the cache/layer integration (not a diff-and-take). Is that worth it next to P1 (fusions) / P2
   (tiled QSA) / P3 (BasinKV), which the survey ranks higher on expected value?
4. **(Closed) Q3 — the reference license.** Answered in §2: all MIT.

## 8. Bottom line

The Looped Qwen4 sidecar is a real, MIT-licensed, opt-in recurrence adapter for our flagship with a
strong author scorecard — but it is **research-stage** (the author never ran end-to-end generation, and
HIP/Metal were not compiled), its **port is an L-sized redesign** of our cell/page QSA cache/layer
integration rather than a clean port, and its **"port only if it holds" gate is a GPU scorecard
reproduction** this run cannot perform. Per the plan's evaluate clause, the question is answered here
and the port does not proceed: **no code changed**. The manager should reproduce the scorecard on a
card (T4 / RX 9070 XT / P40; Metal not applicable) before committing to the redesign.