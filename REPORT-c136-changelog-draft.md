# REPORT - c136-changelog-draft (draft the 1.3.6 CHANGELOG section)

Branch: `saguaro/q1-c136-changelog-draft`, fast-forwarded `ec20e9978 -> d4762a34c` (= `release/1.3.5`, tag
`v1.3.5-rc5`) before any work, per the plan's base.

## What changed

- `docs/CHANGELOG-1.3.6-DRAFT.md` (new): the 1.3.6 section draft, house style (`### Saguaro 1.3.6 (unreleased) -
  DRAFT`), grouped per the plan - Fixes, Speed, Platform (Windows / AMD / Mac / P40), Tools - plus a clearly
  flagged Qwen3.6-35B-A3B / Ornith-1.5-35B intake block. One user-facing line per change: what a user sees, the
  switch name and its default, measured numbers only where the branch states them. No task names, no host names
  (mortar/mangonel/Paul stripped; card model names like "RX 9070 XT", "4x T4" kept), no agent jargon (upstream PR
  numbers and upstream repo credits kept - the shipped changelog uses both).
- This report (force-added past the shared `info/exclude`).

## Tests run

None. Docs-only task: no code changed, the plan names no test modules, and no GPU work was done or is owed from
this task. (Many draft lines say "the card runs are owed" - that belongs to those branches' own card batches, not
to this one.)

## Method

1. Source list: the plan's `/data/llm/logs/opencode-dev/plans/q1/CARD-BATCHES.md` is outside the worktree and has
   no git copy (the rc135-cardplan and int-136 reports record the same finding). The in-worktree reconstruction
   `INT-136-LIST.md` on `saguaro/q1-int-136` (commit `2f38b3774`, 109 review-passed 1.3.6 branches) was used
   instead, plus the branches that passed review after it. All 109 listed branches were found locally - **no branch
   listed was missing**, so the plan's "list any branch you could not find" is empty.
2. Every local `saguaro/q1-*` branch (618) was scanned for a passed review marker; the final set was 112 branches:
   the 109 from INT-136-LIST plus `glm-mortar-slowload`, `ple-locked-double-count`, `gate-mac-setsid` (the latter
   excluded - see below).
3. Per branch: `git diff release/1.3.5...saguaro/q1-<task> -- CHANGELOG.md` (the plan's command), the branch's
   REPORT/FIX-REPORT, and its `docs/SETTINGS.md` diff; then per-line verification against `release/1.3.5`
   (CHANGELOG-text grep and symbol grep, e.g. `SAGUARO_PREFILL_FAST_DEQUANT`, `DS4_STORE_AHEAD`, `pre_rewrite`,
   `IK2_NOTE_OPENINGS`, `state_ok_rule`, `gfx90a`, `table_home`) to decide shipped-vs-new.
4. Draft written, jargon/host-name sweep run over the body (only the meta note and the real path
   `docs/S3-9070-CPU-LANE.md` contain task-ish strings).

## Excluded on purpose (not in the draft)

- **Already shipped in 1.3.5 or earlier** (no 1.3.6 line needed): bl5's four earlier bullets (1.3.4), f11 (1.3.2),
  x7b's two bullets (`SAGUARO_GLM_ROWS_ELASTIC[_GROW]`, 1.3.2), bl50/bl51/bl52 (1.3.4), pr1225
  (`SAGUARO_PREFILL_FAST_DEQUANT`), p126a (terminal monitor: `docs/MONITOR.md`), mp5-metal-yarn (1.3.4 "Mac: two
  conversations at once by default"), f10 (fetch pool), p124y2 (`external_kv`), port-maya-1045 (`DS4_STORE_AHEAD`),
  i6 (`pre_rewrite`), u92b's sub-items already in 1.3.5's changelog (upstream #1384/#1398, GLM commit-state,
  `DRAFT_CONF`/`START`/`LEARN`/`REST`, speed reports), int134b-bl38fix's step-1 crash fix (only the var-dir
  `table_home` part is new).
- **Internal / audit / docs / CI tooling** (no user-facing line): the `*-audit` branches, the `up-*` intake and
  `up1-upstream-intake-14`, `pr-eval-2/3`, `u90-preview`, `p13-host-names`, `docs-sweep-1`, `mac-spec-syncs`,
  `mac-mtl4-encode`, `arch14-*` (7 design docs), the FIX-REPORT-but-no-review branches (bl10, f4, i4-mmq, n1, p1,
  port-basalt-robustness, r2, u1, v1, v2), and `gate-mac-setsid` - its report self-marks "1.3.6, small" but it is
  internal release-CI tooling; the manager can still add a line if it disagrees. Also excluded:
  `ple-auto-hip-lowram` (audit + regression test, no CHANGELOG line), `repeatable-env-nits` and `nits-136-a/a2`
  (report/README wording only), `win-check-gnu-ext` (MSVC `__builtin_bit_cast` -> memcpy fix for DS4 + internal
  tool; arguably user-facing on Windows - flagged for the manager), `k4c-glm-hip-card`, `p125e-ik2-elastic-1`,
  `port-card-batch`, `i8-kld-qwen4-arm`, `ik2-hip-moe-combine`, `gate-macos-build`, `p125a-shutdown-hang`,
  `ple-disk-stalls`, `minp-134`, `ik3` (shipped), and the INT-136-named skips that my scan flagged as passed
  (audit-135, burst-b-attn, mp4, n3-gemma4, q36-p01-text, rc135-cardplan, u92-merge, x7).
- **port-idx-fp16-rope-lazy**: `SAGUARO_IDX_FP16` is already in 1.3.5; the residual `SAGUARO_ROPE_TABLE_LAZY`
  could not be verified as new - excluded rather than risk a duplicate line. Flagged here for the manager.

## Judgement calls (flagged for review)

1. **The q36 block is the top open question.** The `qwen35moe` (Qwen3.6-35B-A3B) engine path was removed in 1.3.0
   ("Removed: the earlier Qwen4 engine (the q36 runtime driver) ..."), and q36-p2/p3/p5 plus x13's staged-tile
   part are based on pre-removal `c13dfb561` and do not contain the removal. Merging them would resurrect a
   removed path. Their lines are in a clearly flagged subsection; if the manager does not intend to revive the
   family, delete the block (and the branches go).
2. **bl46 + bl47 merged into one AMD Inkling 2 line.** int-136 records bl46's `ik2_rdna_iq.inc` as authoritative
   with bl47 appending, and bl47's `docs/SETTINGS.md` owns the `SAGUARO_IK2_RDNA_IQ` switch that gates the IQ
   expert path both branches use - two separate lines would have split switch ownership confusingly. They can be
   split if the manager prefers.
3. **Grouping:** s1/s4/p100 are speed features but sit under Platform/P40 per the plan's grouping; bl46/47/49 are
   speed features but sit under Platform/AMD; s3's diagnostics sit under Tools (they are setup/bench tooling).
   p4, x8, s8, the mmap-page-bound / maya-960 / mtp-vram / gate-expf / bs1p4 fixes sit under Fixes or Speed by
   user impact.
4. **nits-136-b had no independent review**; it was used only as the wording source for the GLM AMD
   registered-tier fix line (including the `CanUseHostPointerForRegisteredMem` detail), with the host name
   stripped. The fix itself is from `glm-mortar-slowload`.
5. **u92b's residual minor switches** (`WIN_PROF`, `SPLIT_EARLY`, `ARC_TUNE`) are not in the draft - they are
   internal diagnostics; noted here only.
6. **p4's line keeps the caveat** that the engine's live call site lands with a card-box follow-up, so until then
   `SAGUARO_PRIORITY_READS` arms the metrics and the reads still schedule as before - the draft must not promise
   more than the branch ships.

## Commits

- `231c3c9d2` - `docs/CHANGELOG-1.3.6-DRAFT.md` (named-path add).
- (this report) - `REPORT-c136-changelog-draft.md` (force-added past `info/exclude`).

No attribution trailers; nothing else touched; `serve/qfn_engine.py` untouched; scratch stayed in `./scratch/`.