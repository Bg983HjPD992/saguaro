# REPORT - notes-135-draft

Date: 2026-12-07 · Branch: `saguaro/q1-notes-135-draft` (base `ec20e9978`, saguaro/dev) · Role: coder,
unattended, CPU only, docs only

## What changed

Wrote `docs/RELEASE-NOTES-1.3.5-DRAFT.md` - a plain-words draft of the 1.3.5 release notes for users,
per the plan. Three short sections: what you get, what to do on update, known limits.

Sources used:

- The CHANGELOG 1.3.5 section on `saguaro/q1-int-135b` - the fuller of the two integration branches
  (`saguaro/q1-int-135` sits at dev's tip `ec20e9978` and carries only the Windows line).
- The merge status of every item the plan names, checked against `saguaro/q1-int-135b`.

What the draft covers:

- **Merged, described:** the Windows source build (Qwen4 / Qwen3.8-Flash-Next / Hy4-Flash, plus Ling on
  AMD), the Dec 7 MTP layer grafted in place on `--update` (with the CHANGELOG's Mortar figures
  105.0 -> 113.0 / 109.6 tokens/s), the Mac models-page fixes, and the Windows docs (WINDOWS.md). Plus a
  one-line "also in this release" note for the default-off switches (`SAGUARO_SOLO_IN_PLACE`,
  `SAGUARO_KV_ELASTIC_VRAM`, `SAGUARO_KV_RESIDENT_ELASTIC`, `SAGUARO_BURST_EDIT`) and the Monitor's
  Speculation tile, so the draft is complete.
- **Pending, marked (not merged into `saguaro/q1-int-135b`):** `--spec-min-p` 0.7 -> 0.5 (branch
  `saguaro/q1-qwen4-minp-05`; q1-int-135b still writes 0.7 at saguaro.py:10753/:11435/:14134), the stall
  fixes (`saguaro/q1-ple-disk-stalls`, `saguaro/q1-no-hard-stalls`, `saguaro/q1-slot-takeover-stall`;
  q1-int-135b carries no `ple_auto.hpp` and no `stall_watch`), and fewer NVMe writes
  (`saguaro/q1-save-write-volume`, `saguaro/q1-save-tuning`; q1-int-135b carries no
  `SAGUARO_CKPT_LIVE_REUSE` and no `SAGUARO_TURN_SAVE_DELAY_S`).

Numbers: only ones the CHANGELOG carries (0.5-1.7 GB of a 10-40 GB shard; 105.0 -> 113.0 / 109.6
tokens/s). None invented.

## Files

- `docs/RELEASE-NOTES-1.3.5-DRAFT.md` (new, 68 lines) - committed as `695e1f28e` (named path, no
  attribution lines).
- `REPORT-notes-135-draft.md` (this file) - committed separately, force-added past the shared
  info/exclude that names `REPORT-*.md` (the house way).
- `PLAN-notes-135-draft.md` left uncommitted (the house rule; it is excluded by `PLAN-*.md`).

## Tests run and their results

None. This is a docs-only change and the plan names no test module, so none ran and none are owed. No
GPU, no engine, no build, no nvidia-smi; nothing outside the worktree read, listed or written.

## Open questions

1. **WORK-QUEUE.md unreadable.** The plan says to read `/data/llm/logs/WORK-QUEUE.md`'s 12-07 entries,
   but that path is outside the worktree and the run rules refuse any read outside it (and end the run).
   I searched the worktree and the whole git history for a copy - there is none. The draft therefore uses
   the CHANGELOG as its only source. If the WORK-QUEUE carries 1.3.5 items or figures the CHANGELOG does
   not, they are not reflected.
2. **The plan's "+7-14%" shorthand.** The plan describes the MTP graft as "(+7-14% decode measured on a
   9070 XT)". The CHANGELOG's figures are "median decode 105.0 -> 113.0 / 109.6 tokens/s" (+7.6% /
   +4.4%). I used the CHANGELOG's figures; the "+7-14%" is not in the CHANGELOG and could not be
   verified, so it is not used. If the WORK-QUEUE carries a +14% measurement, it is not reflected.
3. **REPORT commit vs the plan's rule.** The plan says "never commit REPORT/PLAN files", but the task
   brief explicitly says to write and commit `REPORT-notes-135-draft.md`. I committed it (the house way,
   force-added past the exclude). If the house rule wins, drop this commit before any merge into dev.
4. **Which stall / NVMe-write branches the plan means.** I identified the candidates (ple-disk-stalls,
   no-hard-stalls, slot-takeover-stall for the stalls; save-write-volume, save-tuning for the NVMe
   writes) but am not certain which the plan's "the stall fixes" / "fewer NVMe writes" refer to; the
   pending descriptions are drawn from those branches' content.
5. **The "also in this release" note.** The default-off switches and the Monitor tile are not in the
   plan's list; I added a brief note for completeness. The manager may want it cut.