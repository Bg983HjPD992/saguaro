# REPORT-c135-changelog-check

Read-through of CHANGELOG.md's `### Saguaro 1.3.5 (release candidate rc5, 2026-12-09)` section (lines 22-57) before final.
Base: `d4762a34c` (v1.3.5-rc5, branch `saguaro/release/1.3.5`). Docs-only: no code, no build, no GPU.

Setup note: the worktree branch started at `ec20e9978` (361 commits behind the plan's base); it was fast-forwarded to the
plan's base `d4762a34c` first (a clean `--ff-only`, working tree clean), so the rc5 section existed to review. Only
CHANGELOG.md was edited; the PLAN stays uncommitted (the shared `info/exclude` ignores `PLAN-*.md` and `REPORT-*.md`; this
report is force-added past the exclude, the house way).

## What changed

One commit, `c037ec169`, CHANGELOG.md only (named path), 9 lines / 13 replacements. Every fact and number is kept; nothing
was invented. The host-to-hardware substitutions use the mappings the CHANGELOG's own history section already states
(mangonel = 4x T4, Paul = Tesla P40, mortar = RX 9070 XT - lines 138, 304, 324), so no hardware claim is new.

### Question 1 - lines that contradict each other or describe a fix twice (the ple-auto story)

The ple-auto story is spread over three bullets that do not sit together:

- line 24 (the section's FIRST bullet): the Mac fix - `--ple-io auto` could lock the PLE table in RAM and then be killed
  (found at the rc4 gate).
- line 39: the feature itself - `--ple-io auto`, the new default.
- line 40: the Linux OOM fix - the 1.3.5 release blocker. One bullet tells both rounds: the rc1 round (the expert RAM tier
  counted 0 GiB) and the rc2 round (the stock config's arena counted 0); the rc3 release amended this same bullet with the
  rc2 round. It was not split into separate rc2/rc3 bullets.

They do NOT contradict each other, and no fix is described twice: the Linux OOM fix is told once (line 40, both rounds in
one bullet), the Mac fix is a separate platform-specific fix (line 24), and the feature is the feature (line 39). The
problem is placement, not duplication: a user upgrading from 1.3.4 meets the Mac fix (position 3) before the feature it
repairs is introduced (position 18), so the three read as unrelated items rather than one story.

Recommendation: they should read as one story - group them as feature, then the two fixes (feature -> Linux fix -> Mac
fix; e.g. move the Mac-fix bullet to sit immediately after the Linux-fix bullet). I did NOT apply the reorder: moving a
bullet is a structural/editorial change beyond tightening a line, and the section's bullet order is the maintainer's call.
I did fix the jargon inside the lines (below) so each is self-contained.

No other line in the section contradicts another or describes a fix twice. (Lines 26 and 44 both touch elastic-idle saves
and the 12-07 stall, and lines 46 and 54 both touch the stall detector, but each pair is a distinct fix, not a duplicate.)

### Question 2 - internal jargon a user would not know

Fixed (applied to CHANGELOG.md):

- "the manager" (lines 39, 41, 54) -> "the release manager" / "left to the release manager".
- Host names: mangonel (26, 50), Paul (40, 54, 57), mortar (29, 30, 54) -> the hardware the CHANGELOG's own history names
  (4x T4 / Tesla P40 / RX 9070 XT test host).
- A broken reference: `scratch/ple-disk/run.sh` (line 41). `scratch/` is gitignored (.gitignore:22), so the file does not
  exist for a reader; removed, keeping the measurement fact.
- "the plan's max all-slot gap" (line 41) - the task-plan reference, removed together with the broken path.

Noted, not edited (with reasons):

- rc jargon: "rc1 gate", "rc2", "rc3", "rc4 gate" (24, 25, 40). Release-candidate references; common in changelogs and
  they say when each bug was found. Not in the plan's explicit jargon list. Left for the maintainer.
- "Ken" (27, 51, 52, 53): the maintainer's first name (attribution). "Ken's 12-07 rule" / "until Ken picks" are internal
  shorthand, but a person's name is not in the plan's jargon list and dropping it loses attribution. Left.
- "issue #4" (45): an unresolvable issue reference (no tracker named); cannot be clarified without inventing. Left.
- "the burst-edit port's step A" (34): task-step jargon in a parenthetical. Minor; left.
- Internal code names (FileExpertSource, expert_tier_want, expert_source.hpp, save_core, the STAT, the pump, the settle,
  the giveway band, VLEND/VRECLAIM, the stream plan, the track, beside_chunk, kSwapinBarPages, host_pressure.hpp,
  moe_mmq_tab, kv_stream_release, and the pure-header test names). These are implementation details the section uses
  throughout; rewording them risks losing the fact they carry. Left.
- Date shorthand "12-07" / "12-02" (26, 41, 42, 44, 48, 51, 53). I converted "12-07" -> "Dec 7" only where I was already
  editing the host name (line 26); the rest left. A maintainer may want these normalised to "Dec 7"/"Dec 2" throughout.
- bl/qe ids: none in the rc5 section (they appear only in the 1.3.4 section, which is out of scope).
- Agent names: none (Ken is a person; opencode is a client app, not an agent).

### Question 3 - proposed tightened versions (old -> new), applied

Each line below is a replacement actually applied in `c037ec169`. Numbers, switch names and behaviour are unchanged.

- L26: `mangonel 12-07: 417 parks` -> `a 4x T4 test host on Dec 7: 417 parks`
- L29: `the mortar win11 VM:` -> `a Windows 11 VM on the RX 9070 XT test host:`
- L30: `Mortar (RX 9070 XT, same engine, ...)` -> `The RX 9070 XT test host (same engine, ...)`
- L39: `the card run is the manager's.` -> `the on-card run is left to the release manager.`
- L40: `the rc1 gate's 31 GB Paul box` -> `the rc1 gate's 31 GB Tesla P40 host`
- L40: `the release gate's served smoke on Paul and the mangonel/mortar smoke are the manager's.` -> `the release gate's served smoke on the Tesla P40 host and the 4x T4 / RX 9070 XT smokes are left to the release manager.`
- L41: `the measurement (the plan's max all-slot gap before/after) is \`scratch/ple-disk/run.sh\`, the manager's card.` -> `the before/after max all-slot gap measurement is run on the release manager's card.`
- L50: `measured at mangonel's churn` -> `measured at the 4x T4 host's churn`
- L54: `The gate failed on mortar (a ~90K read) and Paul:` -> `The gate failed on the RX 9070 XT host (a ~90K read) and the Tesla P40 host:`
- L54: `(Paul's 113 s and 56 s, mortar's 10 s)` -> `(the Tesla P40 host's 113 s and 56 s, the RX 9070 XT host's 10 s)`
- L54: `(mortar's 3.2 s: ...)` -> `(the RX 9070 XT host's 3.2 s: ...)`
- L54: `The gate re-run (mortar SLOTS=4, Paul SLOTS=2) and the CUDA/HIP/P40 builds are the manager's.` -> `The gate re-run (RX 9070 XT host SLOTS=4, Tesla P40 host SLOTS=2) and the CUDA/HIP/P40 builds are left to the release manager.`
- L57: `on Paul's P40 (2000 forced tokens).` -> `on a Tesla P40 (2000 forced tokens).`

## Files

- CHANGELOG.md - the only file changed (committed named-path, `c037ec169`; 9 insertions / 9 deletions).
- REPORT-c135-changelog-check.md - this report (force-added past the shared exclude that ignores `REPORT-*.md`).
- The PLAN (`PLAN-c135-changelog-check.md`) stays uncommitted, per the house convention.

## Tests run and results

None. The plan is a docs-only read-through and names no test module; the change is CHANGELOG.md prose only (no code), so
no test module applies and nothing was built or run. No GPU of any kind was used (no CUDA/HIP binary, no engine, no
nvidia-smi). There are no GPU tests to hand to the manager for a docs-only change.

## Open questions

1. Should the three ple-auto bullets be regrouped (feature -> Linux fix -> Mac fix)? Recommended yes; not applied (a
   structural change, left to the maintainer's editorial call).
2. Should the rc references (rc1/rc2/rc3/rc4) be softened for a final-release reader, or kept as fix-history?
3. Should "Ken" be kept as attribution or generalised to "the maintainer"?
4. What is "issue #4" (line 45), and should it be linked or reworded so a reader can resolve it?
5. Should the date shorthand ("12-07", "12-02") be normalised to "Dec 7"/"Dec 2" throughout the section?
6. Should any internal code names be explained or dropped, or does the section's density suit its audience?