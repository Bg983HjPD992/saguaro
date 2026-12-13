# REPORT-topk-reg-minblocks.md

**Plan:** PLAN-topk-reg-minblocks.md (1.3.8, shortlist-138 §3) — item #9489, "QSA top-k register kernel from 2048
blocks (Strata, open)", marked **ZERO code, GPU measure only**.
**Verdict:** the audit's cited file:line applies to this tree — and byte-identically to the plan's named base. There
is nothing to port: the upstream change is already expressible here as `SAGUARO_TOPK_REG_MIN_BLOCKS=2048`, and the
plan defers the decision to a mortar A/B that may ride the mortar batch. Zero code changed; this report is the run's
only file.

## 1. Audit of the cited file:line

- **The citation is exact.** `engines/qfn/src/kernels/cuda/qsa_select.cu:3190-3195` — the plan cites 3190-3193; the
  `getenv("SAGUARO_TOPK_REG_MIN_BLOCKS")` is at :3193 and the default at :3194
  (`return v != nullptr ? (int64_t) std::atoll(v) : (int64_t) 7168;`). The comment at :3190-3191 matches the plan's
  description: "gfx1201: below ~28K cells (7,168 blocks) the 1,024-thread kernel's fixed cost loses to the ref.
  SAGUARO_TOPK_REG_MIN_BLOCKS moves the line (0: the register kernel always); gfx1151's table sets 4096, the
  crossover with the cooperative scan".
- **The 9070 XT's effective default is 7168.** The gfx12 (RDNA4) table in
  `engines/qfn/src/core/arch_defaults.cpp:25-46` does not carry the switch — only the gfx1151 table sets it
  (`{"SAGUARO_TOPK_REG_MIN_BLOCKS", "4096"}`, :62), and a user-set value always wins (:137). A grep over the tree
  finds the 7168 default in exactly one code site (qsa_select.cu:3194); the switch itself is HIP-only — the CUDA
  branch has its own dispatch rule (`kWideMinBlocks`, :3200-3202) this switch never touches.
- **Base check.** This worktree's branch (`saguaro/q1-topk-reg-minblocks`) sits at `cde67168cb`, an ancestor of the
  plan's named base `saguaro/q1-int-138b` (head `93ab48d277`, carrying the 1.3.8 integration merges).
  `engines/qfn/src/kernels/cuda/qsa_select.cu` is **byte-identical** between the two (`git diff HEAD
  saguaro/q1-int-138b -- engines/qfn/src/kernels/cuda/qsa_select.cu` empty), and the base's diffs to
  `arch_defaults.cpp` / `engines/qfn/CMakeLists.txt` do not touch the top-k dispatch path (the base's gfx12 table
  drops 9165's four batch-stack rows — the 12-13 mortar crash, PLAN-gfx12-ckpt-capture — but carries no TOPK row on
  either side; the gfx1151 4096 row and the parity tests are identical). The audit holds on both trees; a future code
  port should still branch from the named base.
- **What the switch moves (HIP / gfx1201).** `qsa_block_topk`'s HIP branch: `counted = active_blocks > 0` (:3174 —
  the prompt path's call carries the block count; decode's does not), `too_small = counted && reach < kRegMinBlocks`
  (:3196), below the line the call goes to `qsa_block_topk_ref` (:3198-3206). Decode keeps the capacity rule and the
  register width — "nothing changes there" (:3171-3172). The A/B therefore touches prompt reads only — exactly the
  plan's "8K-28K prompts".
- **Band arithmetic (4 cells per block).** 7,168 blocks = 28,672 cells (:3190; the same arithmetic at :3211-3212,
  "above ~90K cells (22,528 blocks)"). The plan's band is 2,048 blocks (8K cells) to 7,168 blocks (28K cells): every
  prompt in it flips kernel between the two settings (ref under 7168, register under 2048), while prompts below 8K
  (ref under both) and at/above 28K (register under both) are identical. The wide kernel never enters the band — the
  HIP register kernel's reach is TK_T × TK_PER_MAX = 1,024 × 66 = 67,584 blocks = 270,336 cells (:1108-1114), far
  past 28K.
- **"Same blocks either way" is a pinned invariant.** The register kernel's selection rule is the reference's —
  "radix threshold, ties to the lowest index, cells ascending: identical ids" (:1105-1107) — and `qsa_topk_parity`
  (dispatch vs ref, continuous / 64-level-tied / equal scores) plus `qsa_topk_parity_reg_always`
  (`SAGUARO_TOPK_REG_MIN_BLOCKS=0`: the register kernel on every case — exactly the regime 2048 moves into; its cases
  include a 9,000-cell context inside the A/B band,
  `engines/qfn/src/kernels/qsa_topk_parity.cpp:114-116`) pin it. Both live in
  `engines/qfn/CMakeLists.txt:1676-1684`, inside `if(SAGUARO_ENABLE_CUDA OR SAGUARO_ENABLE_HIP)` (:619) — they build
  and run on the 9070 XT's HIP build.
- **The switch is fully wired already.** `serve/env_switches.py:1840` (the generated switch table),
  `tools/test_repeatable_switches.py:718` (the repeatability pin), `docs/SETTINGS.md:2659` (the gfx1151 row's
  documentation), the ctest env above. Nothing to add.

## 2. What changed

**Nothing — by the plan's own mark.** Item #9489 (Strata's open PR moving the QSA top-k register kernel's floor to
2,048 blocks) needs no port in this tree: the kernel, the threshold switch and the id-parity tests are all here
(§1), and the upstream change is one environment value away (`SAGUARO_TOPK_REG_MIN_BLOCKS=2048`). Per the plan, the
decision rides the mortar A/B (§4): if 2048 wins on the 9070 XT, the follow-up default change rides the mortar batch;
if not, 7168 stays. No output-changing part in this run → no default-off switch owed. No MIT code ported → no NOTICE
credit owed (NOTICE.md already credits Strata broadly, :3-24; this run adds no port).

## 3. Tests run

None. The plan names no test module, and with zero code changes the off-card checks it lists (nvcc/hipcc
`-fsyntax-only`, `tools/check_non_linux.py`, `tools/check_hip_compat.py`) have nothing to validate — the audited
file is byte-identical to the reviewed base's (cde67168cb, itself a MERGE-reviewed commit). No GPU was touched: no
CUDA/HIP binary built or run, no engine started, no nvidia-smi.

## 4. The card test the manager should run (mortar, RX 9070 XT gfx1201, ROCm 7.1; ≤5 min)

The tree's qsa_select.cu is byte-identical to the reviewed base's, so no rebuild is needed if mortar's engine already
carries it; otherwise `./saguaro.sh --update` on the qfn config first. The switch is read from the process
environment at dispatch (qsa_select.cu:3193) and nothing on gfx1201 overrides a shell-set value
(arch_defaults.cpp:25-46, :137), so a plain `NAME=value ./saguaro.sh ...` reaches the engine.

1. **Id parity on the card (~1 min, synthetic, no model).** In the engine build directory:
   `ctest -R qsa_topk_parity --output-on-failure` — both `qsa_topk_parity` and `qsa_topk_parity_reg_always` must
   PASS. This pins "same blocks either way" on this card (the reg-always arm runs the register kernel on every case,
   including the 9,000-cell one inside the A/B band).
2. **The A/B (~4 min GPU).** On mortar's installed qfn config (Qwen4-35B-A3B UD-Q4_K_XL HIP — the one
   docs/AMD_SAGUARO.md:14 says serves 1M there; Qwen3.8-Flash-Next works too, the switch is engine-level), run the
   standard bench once per arm (`--bench-parallel off` to keep the budget):
   - `SAGUARO_TOPK_REG_MIN_BLOCKS=7168 ./saguaro.sh --bench --bench-parallel off` (the default arm)
   - `SAGUARO_TOPK_REG_MIN_BLOCKS=2048 ./saguaro.sh --bench --bench-parallel off` (the #9489 arm)

   Compare the **8K prompt read** figures — the discriminating case: an 8K prompt is 8,192 cells = 2,048 blocks,
   exactly the proposed line (ref radix under 7168, register kernel under 2048) — and the **2K reads** (the control:
   512 blocks, ref under both; they should match within noise). The two arms' greedy answers must be token-identical;
   a divergence is a bug (the parity test would have caught it — report it either way).

   **Reading:** 2048's 8K read ≥ 7168's → the register kernel already wins at the band's floor on this card and 2048
   is a win for the whole 8K-28K band (the crossover sits at or below 8K) — the default change rides the mortar
   batch. 2048's 8K read clearly slower → 7168 stays; #9489 does not apply to gfx1201 (the :3190 comment's ~28K
   crossover holds).

   **Optional middle-of-band check** (only if the 8K line is within noise): one-shot prompt reads at 16K / 24K / 28K
   tokens under both arms — the engine's DONE line carries the prompt and prompt_ms figures the read speed is
   computed from (tools/maya_bench.py:114-131); each read is seconds, the two loads dominate. (The bench harness
   cuts fixed 2K/8K prompts — tools/maya_bench.py:31 — so the middle band needs one-shot runs or a temporary
   PROMPT_SIZES edit; the 8K bench line is the core measurement.)

## 5. Open questions

- **Where the 9070 XT's ref→register crossover really sits.** The 7168 default encodes the ~28K-cell crossover behind
  the :3190 comment; Strata #9489's 2,048 comes from its own card. The two disagree, and the gfx1151 table's own
  measurement has the register kernel winning from 16K cells up on Strix Halo (arch_defaults.cpp:62: ref 1.0 / 2.4 /
  3.9 ms vs scan 0.87 / 0.93 / 1.00 per 2,048 queries at 16K / 20K / 24K cells) — so the A/B (§4.2) is the arbiter
  for gfx1201, owed either way.
- **If 2048 wins: where the line belongs** — the code default (qsa_select.cu:3194, HIP-only, so the CUDA dispatch is
  untouched either way) or a gfx12 table row (arch_defaults.cpp:25-46, the pattern the gfx1151 4096 row set). A
  policy question for the follow-up, with docs/SETTINGS.md and the CHANGELOG owed with it.
- **Base note:** this worktree sits at cde67168cb, behind the plan's named base saguaro/q1-int-138b (head
  93ab48d277); the audited file is byte-identical on both, so nothing here turns on it — but a run that ports code
  should branch from the named base.

No GPU touched; no sub-agents; no questions asked; relative paths only; no scratch files needed; the report
force-added past the shared info/exclude (REPORT-*.md) the house way; the PLAN left untracked as the branch's own
runs left theirs.