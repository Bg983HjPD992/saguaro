# FIX-REPORT.md - the F4 review's findings, answered

Base: `dev` (saguaro/dev). Branch: `saguaro/q1-f4-picture-identity`. Date: 12-04.
Reviews: `REVIEW-RESULT.md` (verdict FIX-FIRST) against `PLAN-f4-picture-identity.md` and
`REPORT-f4-picture-identity.md`, on the diff `1261d51..a9dce87`. This round fixes the
FIX-FIRST finding and the cheap nits, one commit each; the items not changed say why
below. No GPU was used: no CUDA/HIP binary, no engine run, no `nvidia-smi`; the card
tests are the manager's and are listed at the end.

## The fixes (one commit per finding)

| Review item | Severity | Commit | What changed |
|---|---|---|---|
| 1. the compiled qfn main rejects `--vision-mmproj` (start regression) | HIGH - the FIX-FIRST driver | `51f54f209` | the compiled main takes the flag |
| 4. Maya: wrong-tower slots never cleaned | nit | `f1dc49c2d` | the age rule now applies to wrong-tower slots |
| 5. q4: the wrong-tower line gated on the engine's tower | nit | `605b99eef` | the gate removed + 5 CPU test checks |
| 6. report table undercount (the generate.cpp row: 35) | nit | `0672d928e` | the row reads 58 |

Not changed, with the reasons: finding 2 (MEDIUM - deferred deliberately, below),
nit 3 (the manager's note, below), nit 7 (the review calls it acceptable).

## Finding 1 (HIGH) - fixed: `51f54f209`

**The regression.** The F4 pass-through (`engines/qfn/serve/server.py` `engine_args`,
regenerated into `serve/qfn_engine.py` - the review verified the generated file
byte-identical to the generator output) hands `--vision-mmproj <path>` to the engine
for ANY config with a real `vision.mmproj`. Only the runtime driver knows the flag:
the family switch (`engines/qfn/src/program/generate.cpp:3027`) routes a `qwen35moe`
model and a runtime-sized `qwen4exp` to `strata::qwen35::run`
(`engines/qfn/src/qwen35/q36_engine.cu:8150` takes the flag, commit `7ffe05023`);
every other model falls through to the compiled main's arg loop, where an unknown flag
is an error (`generate.cpp:3445` -> `usage()` -> `return 2`). Qwen3.8-Flash-Next and
Qwen4 at Flash-Next's size are COMPILED geometry
(`engines/qfn/include/strata/core/geometry_table.hpp:81-82`) and picture-enabled
configs of them are real (`serve/fixtures/metrics-mangonel.json`:
`"model": "Qwen3.8-Flash-Next-UD-Q4_K_XL"`, `"images": true`, `engine_kind: qfn`).
Such a config started before the branch and exited 2 after it: the server could not
load the model at all - a NEW start failure on a path that used to work.

**The fix.** The review's first option - which its own note makes the only workable
one for this binary: "the qfn block cannot be scoped by family because one binary
serves both paths - the geometry is decided from the model header at engine start."
(The shared server's GLM block can be scoped by family because the GLM line engines
are separate binaries - a different situation; that block, `serve/server.py`, was
already correctly scoped in `3d6df1be2`.) So the compiled main now takes the flag,
consumed into `Options` exactly as the review prescribes ("consume into Options, used
once finding 2 lands"):

- `engines/qfn/src/program/generate.cpp:859-864` - `Options::vision_mmproj`,
  documented: the server hands it to every picture config; the runtime driver (q36)
  binds it; the compiled path's session identity does not bind it yet.
- `:3282` - `--vision-mmproj PATH` in the arg loop, mirroring Maya's parse
  (`src/program/generate.cpp:5691`) and q36's (`q36_engine.cu:8150`), using the
  loop's own `next()` value helper.
- `:1039-1042` - the usage line, stating plainly that this compiled path takes the
  flag but does not bind it yet, so the finding-2 deferral stays honest in the
  engine's own help.

The family-switch path (q36) and the Mac's `qwen4exp` (extracted driver ->
`src/metal/qwen4/q4_metal.cpp:1785`, commit `7d0887614`) already took the flag; the
compiled qfn main was the only gap. No server change was needed or made: the
pass-through the review verified is correct as it stands, and no Python was touched
this round (so `serve/qfn_engine.py` was not regenerated - there was nothing to
regenerate from).

**Verification.** `generate.cpp` is a CUDA TU and this box has no `nvcc`/`hipcc`
(only `c++`/`python3`), so it is not built here - the same constraint
REPORT-f4-picture-identity.md recorded. The change is three additive lines in the
established pattern. The manager's check is card-list item 0 below: a
picture-enabled compiled-geometry config starts - no `exit 2` on `--vision-mmproj`.

## Nit 4 - fixed: `f1dc49c2d`

**The hazard.** The `wrong_tower` branch won over the age check
(`src/program/generate.cpp:1579` before), so a slot saved with a tower that never
comes back stayed in the slot dir forever; q36 removes aged files BEFORE its scan
(`engines/qfn/include/strata/qwen35/session_folder.hpp:122-126`), and Maya's own
scan removes an aged slot that does match. The prefix-only wrong-tower test
(`:1527-1531`) also kept a damaged `.meta` that happens to start with
`slot_identity + " mmproj="` - the review: "bounded and unlikely, but it is never
removed either."

**The fix.** The wrong-tower branch now applies the same age rule
(`:1579`: `} else if (wrong_tower && slot_age_days(p) <= slot_days) {`). A young
wrong-tower slot is still left alone and said once (swapping the tower back reads it
again - the pattern q36, qwen4-metal and Maya all follow); an aged one is removed
with the rest, counted in the "not this model's or incomplete - removed" summary.
That also bounds the damaged-`.meta` half: such a file is no longer kept forever,
but removed once past `slot_days` like any other aged slot. The prefix-only test
itself stays prefix-only - the review calls it bounded and unlikely, and
`meta_read`'s `il` bound (`:1523`) still refuses a damaged `.meta` before any large
read; a full tower-field shape test would parse another engine's file name for a
case the review does not ask to close. Comments updated (`:1509-1512`, `:1580-1584`).

**Verification.** `glm_pack_generate` is a CUDA TU - not built here (no nvcc). An
additive condition plus comments; the manager rebuilds saguaro-glm (card list
item 1) and the new checks are card-list item 3.

## Nit 5 - fixed: `605b99eef`

**The inconsistency.** `Folder::open`'s "kept, not reused" line was gated
`!tower.empty()` (`src/metal/qwen4/q4_saves.hpp:478` before), so an engine started
WITHOUT `--vision-mmproj` silently kept tower files, while q36 says why in the same
case (`session_folder.hpp:130` fires whenever walk reports "picture tower",
including `id.vision == 0`).

**The fix.** The gate is removed (`q4_saves.hpp:477-485`): the line fires whenever
the kept file carries a tower field (the prefix check is unchanged), matching q36
and the plan's "one log line saying why". The keep itself - not indexed, not
removed - is unchanged.

**Test.** The folder's tower handling had no coverage (the tower checks exercise
`write_file`/`read_file` directly; every Folder test runs `quiet` with no tower).
Five checks added (`q4_saves_test.cpp:288-318`): an engine without a tower does not
index a picture file saved with one and leaves the file alone; the engine with the
same tower indexes it. Run on CPU from a scratch-relative copy (the repo form
writes `/tmp`, outside the worktree - the review's approach): **64 checks, 0
failed**; the 59-check baseline was re-verified by building and running the
review's pre-change copy (`scratch/q4_st_review.cpp`). The stderr line itself is
not asserted (the harness runs quiet; capturing stderr is not worth it for a
log-line nit) - it is verified by inspection and the manager's card test
(item 3 below).

## Nit 6 - fixed: `0672d928e`

`REPORT-f4-picture-identity.md:228` listed `src/program/generate.cpp | 35`; the
reviewed diff (`1261d51..a9dce87`) is 50 insertions + 8 deletions = 58 changed
lines - the table's convention (git --stat totals: `session_log.hpp 54` = 40+14,
`q4_saves.hpp 64` = 54+10, `q4_metal.cpp 20` = 15+5). The row now reads 58. The
table stays the record of the F4 change as reviewed; this round's commits are
listed here, not folded back into it.

## Not changed, and why

### Finding 2 (MEDIUM) - the compiled qfn path's session identity still has no tower: deferred, deliberately

`strata::core::SessionFileIdentity`
(`engines/qfn/include/strata/core/conversation_file.hpp:27`) has no tower, and its
`SavedConversation` holds pictures: a compiled-geometry Qwen4 can still continue a
picture conversation on the old tower's state after a swap. It is NOT changed here,
for these reasons:

1. **Scope.** It is the review's MEDIUM, not the FIX-FIRST driver - the verdict
   paragraph is "one HIGH regression", and the review's "before any card run" list
   (REVIEW-RESULT.md:109-110) requires only finding 1. The original coder deferred
   it "with an explicit question for the manager" (REPORT-f4-picture-identity.md:174-185),
   and the review answers that question: the card-test model Qwen4-35B-A3B is a
   Runtime row (`geometry_table.hpp:83`), so the report's own card test is covered
   by the q36 fix. Only picture-enabled COMPILED-geometry configs
   (Qwen3.8-Flash-Next / compiled-size Qwen4) reach the gap - and since `51f54f209`
   those configs START; their picture conversations are merely still not tower-bound.
   That is a pre-existing gap, not a regression from this branch.
2. **It is a core persistence-format change with real design decisions**, not a
   transcription of q36 (the review: "fixing finding 1 in the compiled main is the
   natural place to land this" - finding 1 is landed; this is the follow-up it
   pointed at):
   - **Where the binding lives.** Two formats carry the identity: whole session
     files (v1/v2 `.session` - a 64-byte header with model/config at 16/24 and two
     reserved u64s at 40/48 that must be zero: `conversation_file.cpp`
     `header_bytes`, checked in `read_impl` / `session_file_peek` /
     `session_file_map`) and the appending session log (v3 `.sessionlog` -
     `session_log.cpp` `header_bytes` / `open_log`). "Only conversations that hold
     pictures" (the plan's preference: text-only stays reusable) needs a header
     field plus a read rule in each path, and the write side must know the
     conversation holds pictures (`SavedConversation`'s live/checkpoint/stage
     `imgs`).
   - **Per-file vs per-record.** q36 binds per record (version 2 + vision per
     record, `session_log.hpp` walk). The compiled append log writes the identity
     header ONCE per file and extends in place: a conversation that starts
     text-only and later adds pictures would keep an unbound header while its file
     grows - binding it correctly needs either a whole-file rewrite when pictures
     first appear, or a per-commit field. A format decision.
   - **Keep vs delete on mismatch.** `SessionDir::open` deletes any file whose
     identity does not match (`session_dir.hpp:5`, `session_dir.cpp:100-110`) - a
     tower-mismatched picture file would be DELETED on swap, unlike q36 /
     qwen4-metal / Maya, which leave it alone so swapping the tower back reads it
     again (the pattern this branch established and the review verified). The
     plan's "not reused (read again)" is satisfied either way, but matching the
     branch's pattern needs a refusal-reason signal (q36's folder string-matches
     "picture tower", `session_folder.hpp:130`).
   - **Strict vs lenient for a picture file saved without a tower.** q36 is strict
     (a version-2 record whose vision differs from the engine's is refused,
     including by an engine started without a tower). Mirroring that needs the
     header to record "this file is a picture file" separately from the tower
     value, because "text-only" and "picture saved without a tower" would
     otherwise both read as unbound.
3. **It cannot be verified end-to-end here.** The engine plumbing lives in
   `generate.cpp` (a CUDA TU; no nvcc on this box). The core parts ARE
   CPU-testable - the review names `engines/qfn/src/core/session_log_test.cpp` and
   `conversation_file_test.cpp` - but the SessionDir policy and the engine wiring
   need the full build the manager has. Landing it unattended, unverifiable,
   inside a review-repair run risks exactly the kind of core-path regression this
   review exists to catch.
4. **What was done to keep the gap honest and ready.** Finding 1's commit carries
   the flag into `Options::vision_mmproj` (the review's "consume into Options,
   used once finding 2 lands"), and usage() says the compiled path does not bind
   it yet. The plan's example ("q36's session_log / conversation-cache identity in
   engines/qfn/src/") arguably names this site too (REVIEW-RESULT.md:41-42), so it
   should land - as its own reviewed change, with the four decisions above
   settled, on the CPU-testable core plus the manager's build.

### Nit 3 (rollback hazard) - no code: the manager's note is below

The review: "Worth one line in the manager's notes; not a merge blocker." The line
is in Manager notes. Making old binaries leave new files alone would mean reworking
the committed, CPU-tested format choices (q36's version-2 records, Maya's
identity-length rule, Metal's tower field) for a hazard that only exists on a
downgrade - the review does not ask for it, and it is not a merge blocker.

### Nit 7 (Maya has no CPU test) - not changed: the review calls it acceptable

"Disclosed in the report and commit message; acceptable, noted for completeness."
The identity rule lives inside `glm_pack_generate`, a CUDA TU with no seam
(REVIEW-RESULT.md:65-67); adding one is an engine refactor, not a nit fix. The
rule is identical in shape to q36's (58 CPU checks, `q36_session_test.cpp`) and
q4's (64 CPU checks, `q4_saves_test.cpp`), and the manager's GLM
conversation-save tests (card list item 3) cover the engine on its platform.

## What was run (all CPU; nothing outside the worktree; no GPU)

- **q4_saves_test** (`src/metal/qwen4/q4_saves_test.cpp` - the plan's identity CPU
  test for the Mac engine, named in REPORT-f4-picture-identity.md), built per the
  report's command from a scratch-relative copy (`scratch/q4_st_nit5.cpp`,
  identical to the repo test except the mkdtemp template is
  `scratch/q4saves-XXXXXX`, because the repo form writes `/tmp` - outside the
  worktree):
  `c++ -std=c++17 -O2 -Wall -Wextra -pthread -Isrc/metal/qwen4 scratch/q4_st_nit5.cpp -o scratch/q4_st_nit5_bin`
  -> **`q4_saves_test: PASS (0 failed)`**, 64 checks (was 59; the 5 new ones pin
  the folder's tower handling). The baseline was re-verified by building and
  running the review's pre-change copy (`scratch/q4_st_review.cpp`): 59 checks,
  PASS. One pre-existing `-Wmissing-field-initializers` warning
  (`q4_saves.hpp:526`), not from this diff - the review noted the same.
- **Not built here (no `nvcc`/`hipcc` on this box; CUDA/Metal TUs):**
  `engines/qfn/src/program/generate.cpp` (finding 1) and `src/program/generate.cpp`
  (nit 4). Both changes are additive lines mirroring the sibling engines' flag
  parses / the existing age rule; the manager rebuilds both engines (card list
  item 1).
- **No Python changed this round** - the pass-through the review verified
  (`engines/qfn/serve/server.py`, `serve/qfn_engine.py`, `serve/server.py`) is
  correct as it stands and untouched; `serve/qfn_engine.py` was therefore not
  regenerated (nothing to regenerate from). `python -m unittest discover -s serve`
  stays on the manager's regression list.
- **No GPU:** no CUDA/HIP test binary, no engine run, no `nvidia-smi`.
- **Inside the worktree:** every temp file, binary and commit message is under
  `scratch/` (gitignored); the q4 test's repo form writes `/tmp` -> it was run from
  the scratch-relative copy (the review's approach). No path outside the worktree
  was read, listed or written.
- **Commits:** one per fix; only the files each change touched were `git add`ed
  (never `-A`); no Co-Authored-By / Claude-Session / Assisted-by lines.
  FIX-REPORT.md is force-added over `.git/info/exclude` (like
  REPORT-f4-picture-identity.md) and says so.

## GPU tests left for the manager (none run here)

Carrying the report's card-test list (REPORT-f4-picture-identity.md:139-165) and
the review's addition (REVIEW-RESULT.md:105-116), updated for this round:

0. **Finding 1's check (the review's pre-condition, now resolvable):** a
   picture-enabled COMPILED-geometry config - Qwen3.8-Flash-Next with
   `vision.mmproj` (cf. `serve/fixtures/metrics-mangonel.json`), or a
   compiled-size Qwen4 - starts: `saguaro-qfn` no longer exits 2 on
   `--vision-mmproj`. Before this round such a config could not start at all.
1. **Rebuild** the three engines on their platforms - q36/saguaro-qfn CUDA+HIP
   (finding 1 touches `engines/qfn/src/program/generate.cpp`),
   saguaro-qwen4-metal on macOS (nit 5 touches `q4_saves.hpp`, a host header the
   Metal engine builds with), saguaro-glm CUDA (nit 4 touches
   `src/program/generate.cpp`) - and the vision readers.
2. **The plan's card test** on a Qwen4 picture setup (save a picture chat, swap the
   mmproj, restart -> read again with one log line; a text-only chat still reused;
   an old picture file still reads) - and FIRST confirm which geometry path the
   card-test Qwen4 uses: Qwen4-35B-A3B is a Runtime row (`geometry_table.hpp:83`),
   so the report's own card-test model is covered by the q36 fix; compiled ->
   finding 2 is owed (above).
3. **This round's new checks:**
   - Maya (nit 4), with `SAGUARO_GLM_SLOT_KEEP=1`: an aged wrong-tower slot (past
     the slot-days limit) is removed at startup and counted in the "removed"
     summary; a young one is kept and said once; a text-only slot is reused across
     a swap.
   - Metal (nit 5): an engine started WITHOUT `--vision-mmproj` logs "session dir:
     <file> kept, not reused: saved with another picture tower" for a tower file
     (it was silent before); with the flag, the same-tower file is indexed and
     reused.
4. **Regression:** the existing q36 / Mac / GLM conversation-save tests on their
   platforms, and `python -m unittest discover -s serve`.

## Manager notes

- **Rollback hazard (nit 3 - the review's line):** downgrading an engine binary
  after picture conversations were saved with the new identity loses those saves -
  an old q36 binary reads a version-2 log as "an unsupported session log version",
  damaged not foreign, and deletes it (`engines/qfn/include/strata/qwen35/session_log.hpp`
  walk's version check; `session_folder.hpp:133-137` removes damaged files); an old
  Maya binary requires the identity length to be exactly the base and removes the
  tower-bound slot as foreign (`src/program/generate.cpp` `meta_read`);
  qwen4-metal leaves wrong files alone (`src/metal/qwen4/q4_saves.hpp`
  `Folder::open`). Not a merge blocker (the review); avoid downgrades after
  picture saves, or accept losing those slots.
- **Finding 2's question (the original coder's, now answerable):** which geometry
  path do the production picture configs use? Runtime (Qwen3.6 / Qwen4-35B-A3B via
  q36) -> covered and CPU-tested. Compiled (Qwen3.8-Flash-Next / compiled-size
  Qwen4) -> they START since `51f54f209`, but their picture conversations are still
  not tower-bound; if those configs' session files matter, land finding 2 as its
  own change (the four decisions above; the core parts are CPU-testable via
  `engines/qfn/src/core/conversation_file_test.cpp` and `session_log_test.cpp`,
  which the review names).

## Commits this round (on top of `a9dce87e2`)

```
51f54f209 qfn (engines/qfn): the compiled main takes --vision-mmproj (...)   finding 1 (HIGH)
f1dc49c2d maya (GLM, src/program/generate.cpp): an aged wrong-tower slot ...  nit 4
605b99eef qwen4-metal (src/metal/qwen4): the wrong-tower "kept, not reused"   nit 5
0672d928e F4 report: the files-changed table's generate.cpp row (35 -> 58)    nit 6
<this>   FIX-REPORT.md (force-added over .git/info/exclude, as the F4 report was)
```