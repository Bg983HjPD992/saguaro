# REPORT - R9: GitHub release notes for 1.2.6 (draft)

Docs only, no GPU, nothing outside the worktree. Branch `saguaro/q1-r9-release-notes-126` at `dc60f6de7`.

## What changed

- **docs/release-notes-1.2.6.md (new, 65 lines)** - the 1.2.6 release body, committed as `14d0e9672`.
  Same length class, order habit and voice as ref/release-notes-1.2.5.md: a 3-line lead paragraph (headline:
  Ling-3.2-air and ERNIE-5.5-Flash as new models; Hy4 on AMD's growing K/V back on by default; Inkling builds on
  Pascal again; the chat priority control; Project Maya v1.1.88 base), then **New models / AMD / Pascal / Web page /
  Setup and upgrade notes / Known issues**, plain prose, measured numbers only, no task names, no labels.
- **REPORT-r9-release-notes-126.md (this file)** - force-added past the shared `REPORT-*.md` exclude, the house way.

## Sources per claim

- CHANGELOG.md's 1.2.6 draft section (lines 22-61) - the source of truth - supplied the Hy4 AMD bullet verbatim in
  content (2 MiB steps, whole-backed-prefix grant, RX 9070 XT 8K/40K no refused grow, `HY4_KV_VRAM_ELASTIC=0`), the
  Inkling keep-off read-agreement item (Web page section), the price-refresh item, and the whole ERNIE item
  (quants/sizes, pack, renderer, 1M elastic, 256K/512K/1M offer + extrapolation wording, the RTX 5070 and
  `DS4_ERNIE_RX` RX 6700 figures, docs/ERNIE55.md + docs/MODELS.md links).
- The W3 priority-control wording reuses the repo's own CHANGELOG item (CHANGELOG.md:319-325) - see the misplacement
  note below; it describes behaviour merged after 1.2.5, so it belongs to 1.2.6.
- Ling's figures (expert counts, quant sizes 36.9/46.0/59.2 GB, ~48/56/68 GB at 262K, NVIDIA Linux + Windows,
  Pascal 6.1 second class, vision file, `--drafting auto` semantics, context menu + elastic K/V past 262144,
  one answer at a time) are only from docs/MODELS.md's Ling section and docs/LING.md - the CHANGELOG makes no Ling
  claim (see below).
- Pascal section: commit 1a4b5a427 (the two-GPU mailbox wait's `__nanosleep` (sm_70+) broke the P40 build of
  saguaro-ik2 in 1.2.5; now spins plainly on sm_6x) + 660a68287/72efa6757 (tools/check_pre75.py keeps sm_70+
  intrinsics out of the Pascal-tier engines' unguarded paths) + 1.2.5's own "Pascal / Volta build outright from the
  arch list" line for the lead-in.
- Known issues: setup words - `LING_HIP_PENDING` and check_pc's one-line refusal (saguaro.py:841-847, 1868-1873,
  9407-9408; the picker's "not on this PC's GPU yet" row pinned by tools/test_setup_amd.py:84), and check_pc's
  Pascal warning that names only Inkling and saguaro-qfn as measured (saguaro.py:1947-1952). The Mac line states
  the absence of the parallel/YaRN work (nothing metal/YaRN-related landed in `v1.2.5..HEAD` for the Mac).
- The Ling drafting line is the plan's own sentence, marked "(Manager: keep or delete this line.)" - no drafting
  fix exists in `v1.2.5..HEAD` (the only post-merge fixes are the `--expert-profile` refusal and the sm_6x
  `__match_any_sync` emulation), so the line stands per the plan's "if its fix does not make the release" case.

## Merged since 1.2.5 with no CHANGELOG 1.2.6 line (listed here, no notes text invented)

From `git log --first-parent v1.2.5..HEAD --merges` (11 merges) plus the two dev commits after the integration:

1. **Ling-3.2-air end to end** (u84b engine intake, pr1369 `--layer-split`/`--tp`/MTP-under-`--tp`, L0 build +
   setup integration, L1 elastic K/V + YaRN past 262144, L2 conversations kept by default + restore byte budget,
   L3 AVX1 CPU lane + Pascal 6.1 second class + opt-in `SAGUARO_GLMD_MLA_DEC_RDNA`, L4 the real PAUSE with the
   keepread word + the shared fatal-signal stack print): **the 1.2.6 CHANGELOG section has no Ling bullet at all**.
   The notes' Ling text leans on docs/MODELS.md + docs/LING.md only. The manager likely wants a CHANGELOG line.
2. **W3 UI priority control** - its CHANGELOG item sits in the *released 1.2.5* section (CHANGELOG.md:319 under the
   1.2.5 heading at :62), flagged by the m126 review as the plan-rule slip; it should be re-homed to 1.2.6 before
   the cut. The notes use its wording because it describes what 1.2.6 ships.
3. **rc2 / Pascal guard** - tools/check_pre75.py, its tests.yml step, its docs/RELEASE-CHECKS.md row, and the
   underlying 1a4b5a427 Inkling sm_6x spin fix: no CHANGELOG line (the notes' Pascal section is the only place
   this surfaces, and it stays inside the plan's named claim).
4. **pr1243 DS4 W4A8 on AMD** - `SAGUARO_DS4_MXFP4_WMMA_FP8` (RDNA4 FP8-matrix prefill for MXFP4 experts, flipped
   to default OFF / opt-in here): no CHANGELOG line, and the plan's outline does not name it, so it is not claimed
   in the notes.
5. **pf1 QFN even prefill chunks** (`SAGUARO_QFN_EVEN_CHUNKS`): no CHANGELOG line; internal, omitted from the notes.
6. **h1 `--bench --compare` harness fixes, ci4 serve-test speed-up, t8 test_stop flake fix**: internal, no
   CHANGELOG line, nothing user-facing claimed.
7. **Tip fixes after the m126 integration** (unreleased, in HEAD): 9917010d7 (Ling/GLM indexer: the HM3
   `__match_any_sync` (sm_70+) emulated by shuffles on sm_6x - the P40 build of saguaro-ling failed on it) and
   dc60f6de7 (add_profile: only GLM configs get the shipped GLM expert profile - saguaro-ling refused
   `--expert-profile` at start, found in the 12-02 T4 smoke). Listed, not narrated in the notes.

Covered by CHANGELOG lines and therefore in the notes: p1 (prices), g15+g16+3cc532d49 (Hy4 AMD, default back on),
i3 (Inkling read keep), e1+e2 (ERNIE), m126 (integration of the above).

## Tests run

None - the plan is docs only and names no test module; nothing executable changed. Read-only commands only
(`git log`, `git show`, `grep`, file reads). **No GPU was used**: no CUDA/HIP binary, engine, or nvidia-smi load.

## GPU tests left to the manager

- sm_61 P40 builds: QFN + Inkling (CI has no sm_61 runner; tools/check_pre75.py is the source-read stand-in) and
  now also saguaro-ling (first build after 9917010d7) + a P40 run of Ling (setup says plainly it is unmeasured).
- Ling on AMD: `tools/hip_syntax_check.py` for src/ling (gfx1100 / gfx1201) - the gate `LING_HIP_PENDING` waits on -
  then card runs; ERNIE: a pure-AMD run (none measured yet), the `DS4_ERNIE_RX` side-card figures re-check, 1M
  elastic reads and the needle; the W4A8 KL run (tools/card_tests/ds4_w4a8_kl.sh).
- Hy4 AMD elastic K/V card re-check (already passed on the RX 9070 XT per the CHANGELOG line; the release-time
  re-run stands as the manager's).
- Ling's PAUSE/keepread end-to-end and the fatal-signal trace rows; the priority UI by eye (the m126 review's
  browser list); QFN even-chunk card rows; the L0 card tests; reads past 262144; the `--tp` pair.

## Open questions

1. Which drafting fix the plan's conditional line names - nothing drafting-related for Ling is in
   `v1.2.5..HEAD`; the marked line stays until the manager keeps or deletes it.
2. Ling on Pascal: docs/MODELS.md, docs/SETUP.md and the setup *offer* the P40 / GTX 10 as second class while the
   setup's warning says unmeasured there; the notes say both plainly. If the manager prefers "not offered on
   Pascal yet", that is a wording change to the Known-issues line (and arguably to those docs).
3. Re-home the W3 CHANGELOG item from the 1.2.5 section to 1.2.6 (and give Ling its own 1.2.6 bullet) before the
   cut - the notes' source of truth should match what ships.
4. Do the two tip fixes (9917010d7, dc60f6de7) make the release? dc60f6de7 is what lets a T4's Ling config start
   with the shipped GLM profile no longer forced on it.
5. Do 1.2.5's still-open Known issues (stop during a long read on slow cards, the `--batch` re-read, the wrong
   pooled indexer rows on restore, GLM elastic CUDA-only) carry into 1.2.6's list? The draft states only the three
   the plan names.
