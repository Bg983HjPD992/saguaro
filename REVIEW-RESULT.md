# REVIEW-RESULT - topk-reg-minblocks (Strata #9489 audit: the QSA top-k register kernel's floor, 7168 vs 2048)

**Verdict: MERGE.**

Scope: REVIEW-BRIEF.md names `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` - one commit (`b0994957f5`),
one file, +119 lines: `REPORT-topk-reg-minblocks.md` only. Zero code, per the plan's own mark for item #9489
("ZERO code, GPU measure only"). I re-verified the report's audit claim by claim against the tree; every file:line
citation checks out (section 2). No findings at nit level or above; three INFO observations (section 5), none
blocking. The GPU tests are left to the manager and the report's card list stands as written (section 4).

## 1. The diff is what the report says it is

- `git diff cde67168cb..HEAD --stat`: `REPORT-topk-reg-minblocks.md | 119 +` - the only file in the range. No
  source, no CMake, no docs, no generated file touched. The plan's port obligations ("port only what applies;
  output-changing parts behind a default-off switch") are vacuous: nothing applies - the tree already carries the
  switch that expresses #9489's line as one environment value, which is exactly the plan's own framing ("A/B
  `SAGUARO_TOPK_REG_MIN_BLOCKS` 7168 ... vs 2048").
- "Behaviour with the feature OFF unchanged" is trivially satisfied: the engine binary is untouched, so every path
  - on and off - is byte-identical to the base. For the record, the audited switch is HIP-only: `kRegMinBlocks`
  lives inside `#if defined(__HIPCC__)` (engines/qfn/src/kernels/cuda/qsa_select.cu:3189-3195) and the CUDA branch
  has its own rule (`kWideMinBlocks`, :3200-3202) the switch never touches - so CUDA dispatch is identical on both
  sides of any A/B, as the report states.

## 2. The report's audit, verified claim by claim

Every citation reproduced at its cited line:

- **The switch and its dispatch** - `getenv("SAGUARO_TOPK_REG_MIN_BLOCKS")` at qsa_select.cu:3193, the 7168 default
  at :3194, the comment at :3190-3191 (the plan's 3190-3193 citation sits inside it, and the quoted comment text
  matches); HIP branch `counted = active_blocks > 0` at :3174 with the decode carve-out comment at :3171-3172
  ("nothing changes there"); `too_small = counted && reach < kRegMinBlocks` at :3196; the ref fallback at
  :3198-3206; the wide-kernel comment "~90K cells (22,528 blocks)" at :3211-3212.
- **Band arithmetic** - 7,168 blocks x 4 cells = 28,672 cells; 2,048 x 4 = 8,192; the register kernel's reach
  TK_T x TK_PER_MAX = 1,024 x 66 = 67,584 blocks = 270,336 cells (:1108-1114), far past the band, so the wide
  kernel never enters it and only ref-vs-register competes inside. Prompts in (8,192, 28,672) cells flip between
  the two settings (ref under 7168, register under 2048); below 8K and at/above 28,672 both settings agree. The
  report's selection is exact.
- **"The 7168 default in exactly one code site"** - confirmed: the tree's other 7168 constants are unrelated
  (prefill_plan_test.cpp:18's table, generate.cpp:10317's comment, conversation_memory_test.cpp:58's memory
  check); no other site defines the top-k default.
- **The arch tables** - the gfx12 (RDNA4) table at arch_defaults.cpp:25-46 carries no TOPK row; only the gfx1151
  table sets `{"SAGUARO_TOPK_REG_MIN_BLOCKS", "4096"}` (:62, with the 16K/20K/24K-cell ms figures the report
  quotes); a user-set value always wins (:137's skip, `set_default`'s `setenv(..., 0)` at :130). So the 9070 XT's
  effective default is 7168 and a shell-set A/B value reaches the engine - the report's section 4 procedure is
  sound.
- **The parity pin** - both `qsa_topk_parity` and `qsa_topk_parity_reg_always` (the latter with
  `SAGUARO_TOPK_REG_MIN_BLOCKS=0`, CMakeLists.txt:1683-1684) sit directly under
  `if(SAGUARO_ENABLE_CUDA OR SAGUARO_ENABLE_HIP)` (:619) - not inside a BUILD_TESTS guard (the nested
  `SAGUARO_BUILD_TESTS AND SAGUARO_ENABLE_CUDA` block for fusions_parity closes before them) - so they build and
  run on the 9070 XT's HIP build as claimed. The selftest's cases include the 9,000-cell one inside the A/B band
  (2,250 blocks; qsa_topk_parity.cpp:114-116) and check continuous / 64-level-tied / equal-scores id parity - the
  report's "same blocks either way is pinned" claim holds.
- **The wiring** - env_switches.py:1840, test_repeatable_switches.py:718 and SETTINGS.md:2659 all carry the
  switch as the report states; nothing to add.
- **The base check** - `cde67168cb` is an ancestor of `saguaro/q1-int-138b` (head `93ab48d277`, confirmed by
  `git merge-base --is-ancestor` and `rev-parse`); `qsa_select.cu` is byte-identical between the two (empty diff);
  the base's diffs to arch_defaults.cpp / CMakeLists.txt touch no top-k path - the base's gfx12 table drops 9165's
  four batch-stack rows (the 12-13 mortar crash, PLAN-gfx12-ckpt-capture, quoted in the diff), carries no TOPK row
  on either side (a grep of the full diff for TOPK/qsa_topk finds none), and leaves the gfx1151 4096 row and the
  parity tests untouched. The report's "the audit holds on both trees" conclusion stands.
- **The remaining citations** - NOTICE.md:3-24 credits Strata broadly (so, nothing ported, no new credit owed);
  tools/maya_bench.py:31 (`PROMPT_SIZES = (2048, 8192)`) and :114-131 (the DONE-line parse the read-speed claim
  rides on); docs/AMD_SAGUARO.md:14 (mortar's RX 9070 XT serves Qwen4-35B-A3B UD-Q4_K_XL at 1M). All confirmed.

## 3. Plan compliance and the brief's checklist

- **Plan** - audit the cited file:line first: done (REPORT section 1, re-verified above). Port only what applies:
  nothing applies. NOTICE credit for MIT code: nothing ported, none owed. Commit per part: one part (the report),
  one commit. REPORT with the manager's card test (<=5 min): section 4 - parity ctest (~1 min) plus the bench A/B
  (~4 min), with exact commands, controls and a reading rule. The plan names no test modules; the report says so
  in section 3, correctly.
- **Off-card checks I ran, one at a time, CPU only** - `tools/check_hip_compat.py`: rc 0 (every CUDA name the HIP
  build compiles has a mapping; no void* arithmetic; no unmapped CUDA-only declaration). `tools/check_non_linux.py`:
  rc 0 (30 of 31 sources checked, the Linux and non-Linux worlds define the same symbols; 1 designed skip - mtp.cpp
  needs a llama.cpp checkout this tree does not carry, "named, not hidden"). Outputs under scratch/. The plan's
  hipcc `-fsyntax-only` was NOT run: the toolchain path it names lies outside the worktree (forbidden by this run's
  rules), and with zero changed files there is nothing to syntax-check.
- **Locks / threads / stdout** - nothing in the diff; no new lock, thread or output line.
- **Generated-file rule** - serve/qfn_engine.py is not in the diff (untouched, as the report states): moot.
- **Paths and secrets** - the diff scanned for `/data/`, `/tmp/`, `/opt/`, `/home/` and secret-shaped strings: zero
  hits; the report cites repo-relative paths only (the mortar config and log names are host-side prose, no paths).
- **Commit hygiene** - the single commit touches exactly REPORT-topk-reg-minblocks.md (`git show --stat`); no
  Co-Authored-By / Claude-Session / Assisted-by / Signed-off trailer; the REPORT was force-added past the shared
  info/exclude's `REPORT-*.md` (line 28) as the report claims; the PLAN is untracked (excluded, as its own runs
  left theirs); the working tree is otherwise clean.

## 4. The manager's card list

The report's section 4 stands as written and is the complete GPU list for this run (left to the manager per this
run's rules, not run here): (1) in the engine build directory, `ctest -R qsa_topk_parity --output-on-failure` -
both `qsa_topk_parity` and `qsa_topk_parity_reg_always` must PASS, pinning "same blocks either way" on the card
(including the 9,000-cell in-band case); (2) the A/B on mortar's 9070 XT - `SAGUARO_TOPK_REG_MIN_BLOCKS=7168` vs
`=2048`, one standard bench per arm with `--bench-parallel off`, comparing the 8K prompt read (the discriminating
case: 8,192 cells = 2,048 blocks, exactly the proposed line) with the 2K reads as control (ref under both, should
match within noise), the two arms' greedy answers token-identical either way. I verified the test names, the
env-var plumbing (no gfx1201 override, user value wins) and the arithmetic the list rides on; this review adds
nothing to it.

## 5. Observations (INFO - no action owed, nothing blocking)

- **INFO-1**: the report's "the switch is read from the process environment at dispatch" (section 4) is loose in
  one respect: `kRegMinBlocks` is a function-local `static` lambda (qsa_select.cu:3192-3195), read once at the
  first dispatch and cached for the process's lifetime. The A/B procedure is unaffected - a shell-set value is in
  the environment before the engine starts and arch_defaults never overwrites a user-set key (:130, :137) - but a
  mid-process environment change would not take effect.
- **INFO-2**: "28K cells" is the :3190 comment's rounding of 7,168 blocks = 28,672 cells; the report's band
  boundary is exact under that definition (it equates the two explicitly in the same bullet). But section 4's
  optional mid-band one-shots say "16K / 24K / 28K tokens": a prompt in [28,000, 28,672) cells (7,000-7,167
  blocks) still takes the ref under the 7168 default and flips to the register kernel at 2048 - it is inside the
  discriminating band, not above it - so those one-shots should carry exact token counts, not "28K".
- **INFO-3**: the report says the worktree's branch "sits at cde67168cb" (section 1) - true of the audited tree
  state; the report's own commit (`b0994957f5`) sits on top of it. Self-reference inherent to committing a report
  about the tree it lands in; no bearing on the audit.

---

This review's runs, off-card CPU only, one at a time: `tools/check_hip_compat.py` rc 0, `tools/check_non_linux.py`
rc 0 (1 designed skip). No GPU touched (no CUDA/HIP binary built or run, no engine, no `nvidia-smi`); no sub-agents;
no questions asked; relative paths only in commands, no `cd`, no `git stash`, no `git add -A`. REVIEW-RESULT.md is
the only file written and committed (it is tracked from the previous run's review, so the plain add needs no force);
nothing else edited or committed; scratch files under `scratch/` (hip_compat.out, non_linux.out).