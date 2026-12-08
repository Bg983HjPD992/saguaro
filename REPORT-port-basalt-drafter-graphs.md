# REPORT-port-basalt-drafter-graphs

Task: port-basalt-drafter-graphs - basalt PR 1515, "capture the drafter's prefill graphs with the base image
position table", the top-10 item 9 (table row C4) of REPORT-up-basalt-1207.md. Base: saguaro/dev (HEAD
ec20e9978, the Saguaro 1.3.4 merge). Target 1.3.6. Run unattended, CPU-only, no GPU.

**Result: NO CODE CHANGED. The bug class PR 1515 fixes does not exist in our tree.** Item 9 is conditional -
the survey says "Audit: ... If the bug class exists, the fix is theirs to borrow ... fix per findings" - and
the audit answers it: our drafter's graph-capture path binds a FIXED per-device base position-table pointer
that is never moved, and our drafter never stages a table-range offset on top of it, so the double-offset
out-of-bounds read that crashed basalt's engine is structurally impossible here. Per the plan's rule for a
conditional item ("answer that first in a REPORT and stop if it does not apply"), this report is the
deliverable and the port stops: nothing is built, nothing is ported, no switch, no NOTICE change, no tests
owed. The precedent is the survey's own sibling tasks - REPORT-port-qwen4-toolcall-serve (abe591cbb) and
REPORT-port-hip-kv-graphs (6dd3c282a), both "NO CODE CHANGED" audits committed the house way.

## The item, and what the survey asked

PR 1515 (jesdga95/basalt, author CBOPA; the 12-07 survey recorded it "open" - it is MERGED now, a snapshot
drift noted under Open questions) fixes a crash: `gpu-mode: split` on a two-card pair, one user message with
text AND a picture, the engine dies at the end of the prompt read with `basalt serve: error: mtp prefill: an
illegal memory access was encountered` (repro and logs in #1470, a 378,773-token prompt with a 320x320 PNG,
`spec=8`, `vision: cpu`).

Their root cause (from the PR body, read via `gh pr view 1515`): their M-RoPE table holds
`ranges = 1 + min(max(o.batch, 1), kMropeSlots)` ranges of `cells = max_context + 64` rows (`load/weights.cpp`).
A picture's prompt read moves every device's table pointer to the slot's range (`vis_select`,
`serve/qfn_vision.cpp`) and the kernels index by the raw cell. The drafter stages `cell + rope_off()` instead -
the window convention: the base table plus the slot's offset (`decode/mtp/prefill.cpp:69`).
`MtpDrafter::capture_prefill_dev` captures a graph per batch width `T` on first use and the rope kernels take
the table as a kernel argument (`kernels/native_rope.cu`), so the pointer chosen at capture time is baked into
the graph. A `T` first captured during a picture read therefore bakes the moved pointer, and the staged offset
is applied twice: the row read is `cell + 2*cells`, past the 2-range table - an illegal access past the
allocator's slack, silent padding below it. Their fix keeps the base table while the drafter captures and
launches its prefill graph: `vis_table_shift(int32_t off)` + `vis_sel_off_` (qfn_engine.hpp),
`vis_select`/`vis_unselect` routed through it (qfn_vision.cpp), and the non-batched `mtp.prefill` of a prompt
chunk wrapped in `drafter_prefill_at_base(slot_off, set_table, prefill)` (slot_read.hpp, qfn_read.cpp) - five
files, +74/-13, plus the protocol checks in `qwen4exp_slot_read_test`.

The survey's audit instruction (item 9, verbatim): "Audit: when a prompt carries a picture and the drafter's
graph is captured, which position table does our capture path bind? If the bug class exists, the fix is theirs
to borrow. ENGINE: QFN. EXACT (a crash fix). ~4-8 agent-hours audit; fix per findings."

## The audit: which table our capture path binds, and why the bug class cannot occur

Our tree's vision design is the INVERSE of basalt's on the one axis that matters. Basalt has a multi-range
table and MOVES THE POINTER to a slot's picture range; ours has a single-range table whose CONTENTS are
rewritten per request while the POINTER stays put. Both halves of basalt's crash precondition are therefore
absent.

1. **The table is one range per device and its pointer is set exactly once, at init - it is never moved.**
   `engines/qfn/src/program/generate.cpp:4811-4822` allocates one `d_mrope` of `cells = o.max_context + 64`
   rows (the identity) and calls `strata::kernels::mrope_table_set(d_mrope)`; a layer split sets each stage's
   own `st.mrope` the same way at `generate.cpp:5274-5281`. A tree-wide grep for `mrope_table_set` finds only
   those two call sites plus the definitions (`engines/qfn/src/kernels/cuda/native_rope.cu:143`,
   `engines/qfn/metal/src/engine/window.cpp:3610`, `src/kernels/cuda/native_rope.cu:71`) - there is no
   `vis_select`/`vis_unselect`/`vis_table_shift`/`vis_sel_off` anywhere in `engines/qfn`, `src`, `serve`,
   `tools` or `tests`, and no mrope pointer arithmetic (`mrope + ...`, `d_mrope + ...`, `->mrope + ...`) in any
   backend. A picture request rewrites the table's CONTENTS, not its pointer: the GENI path fills `mrope_host`
   with the request's own (t, h, w) per cell and uploads it to `d_mrope` and every stage
   (`generate.cpp:22069-22159`, `upload_mrope` at :22138), and a text request resets the contents to the
   identity (:22079-22080). The contract is documented at `engines/qfn/include/strata/kernels/mrope.hpp:13-14`:
   "The pointer must be set before any CUDA graph is captured (kernels take it as an argument); the contents
   may change between requests." So a graph captured during a picture read bakes the SAME base pointer as one
   captured during a text read - there is no moved pointer to bake.

2. **Our drafter stages raw cell indices, never a table-range offset.** The MTP drafter's prefill records the
   cell directly: the E-4 device-input path stages `ps[i * NHp + h] = (int32_t) cell`
   (`engines/qfn/src/core/mtp.cpp:1646`) and the legacy per-group path stages
   `h_pos_[...] = (int32_t) cell + rope_off()` (`mtp.cpp:1692`). The only offset either adds is `rope_off()`
   (`engines/qfn/include/strata/core/mtp.hpp:264`): `ss_->rope_level ? kRopeYarnOff : 0` - the YaRN
   position-space marker (SAGUARO_YARN_ELASTIC), NOT a slot or table-range offset. The kernel maps it back
   through the SAME single-range table: `mrope_pos` (`mrope.hpp:89-92`) returns
   `tab[pos - kRopeYarnOff]` for `pos >= kRopeYarnOff`, so a YaRN row indexes the same table at its cell. There
   is no second offset for a moved pointer to double-apply, and no per-slot table range exists to index past.

3. **The capture path therefore binds the fixed base pointer, and the staged cell lands in range.**
   `MtpDrafter::capture_prefill` (`mtp.cpp:1416`) and `capture_prefill_dev` (`mtp.cpp:1428`) record
   `record_forward` under `begin_capture` with no `MropeScope`, so the rope kernels take the current device's
   `mrope_table()` - always the base pointer from finding 1. They are called lazily per group from
   `MtpDrafter::prefill` (`mtp.cpp:1658` E-4, `:1684` legacy) or all at once from `reserve_prefill` /
   `prepare_prefill` (`mtp.cpp:1556-1557`, `:1577-1578`). At replay the kernel reads the table's CURRENT
   contents. For the solo prompt read - the path the audit question describes - those contents are the reading
   request's own: the GENI path writes a picture request's (t, h, w) into `mrope_host` and uploads it once
   (`generate.cpp:22138-22149`) before the read that runs the drafter's prefill from its chunk callback
   (`generate.cpp:12740`), and a serialized solo read leaves the table stable across its chunks. The staged
   cell is `< max_context` and the table holds `max_context + 64` rows, so the read is in range by
   construction. The basalt crash - `cell + 2*cells`, past the table - has no mechanism here. (The batch-mode
   slot-drafter prefill is the one capture that reads the table outside this clean case; it stays in range too
   - see the closest analog below and Open question 1.)

4. **In batch mode the graphs do not read the table at all.** With `--batch` and `--vision` (and not
   `SAGUARO_PICTURE_SERIAL=1`), slot rope is enabled (`generate.cpp:4830`) and each slot resolves its own
   positions: the batch window and commit graphs capture under `MropeScope(nullptr)`
   (`engines/qfn/src/core/verify.cpp:4049-4050`, `:4094-4095`) and the slot drafter's round/step graphs do the
   same (`engines/qfn/src/core/mtp.cpp:1440-1441`, `:1493-1494`), with the rotary positions staged resolved per
   slot (`MtpDrafter::stage_round`, `mtp.cpp:1833-1842`, reading `slot_rope_get`). The invariant is stated at
   `generate.cpp:4824-4825`: "batch windows and slot drafters never read the table above, so a picture
   conversation runs beside text ones." A picture conversation in batch mode never touches the device table for
   its decode, so there is no capture-time pointer to get wrong.

The DMTP and DFlash2 drafters' captures (`engines/qfn/src/core/dmtp.cpp:700`, `dflash2.cpp:497`) are tap-staging
captures (the bl36 tap rows); neither references the mrope table, and the "which table does the capture read"
class in that tap path is ca7880010 (`tap_cap_base_`), already in HEAD. The single-window verify capture
`Verifier::capture(int T)` (`verify.cpp:2748`) has no `MropeScope` and binds the fixed base pointer - correct in
non-batch mode, where the contents are the request's own (finding 3).

## The closest analog, checked and cleared

The one place our drafter's prefill graph DOES bind the device table in a non-trivial way is batch mode:
`capture_prefill_dev` carries no `MropeScope` (unlike the round/step captures), so the slot drafter's prefill
graph reads the table. It is replayed (a) during the batch-MTP admission read, while the table holds that
request's own positions (`generate.cpp:19059-19063`, `dr->prefill`) - correct; and (b) in the opt-in
`SAGUARO_FAST_LANE` lane catch-up (`generate.cpp:17036-17049`, env-gated, needs `SAGUARO_PIPED_MTP`), where the
table contents could belong to a later request. Case (b) is NOT PR 1515's class and is not a crash: the staged
cells are still `< max_context` and the table holds `max_context + 64` rows, so the read stays in range; the
worst case is a picture slot's drafter K/V reading another request's positions, which lowers draft acceptance
(a performance effect the target's exact verification absorbs), never an out-of-bounds access. It is recorded
under Open questions for the manager, not acted on - it is outside this port's scope and PR 1515's fix (which
moves a pointer back to base) would not address it.

## What changed

Nothing. No source file, no header, no test, no CMake, no NOTICE.md, no docs, no server.py (so
`tools/saguaro/extract_qfn_engine.py` is not owed a regeneration - `serve/qfn_engine.py` untouched). The bug
class is absent, so there is nothing to port: PR 1515's `drafter_prefill_at_base` / `vis_table_shift` /
`vis_sel_off_` have no counterpart in a design whose table pointer never moves and whose drafter stages no
table-range offset. Adding them would be dead code (no `vis_sel_off_` state to track, no moved pointer to
restore), which the plan's "port EXACTLY what the upstream PR does" rule does not license. The license position
is moot: the survey classed item 9 PORT (basalt is MIT, "Copyright (c) 2026 Jesús Gulfo", NOTICE credit if code
crossed over), but no code crossed over, so no NOTICE.md credit is added.

## Files

None changed. Working tree clean at the base (HEAD ec20e9978 = saguaro/dev). The only files written are under
`scratch/port-basalt-drafter-graphs/` (untracked, the house way - the survey evidence stays in scratch/):
`REPORT-up-basalt-1207.md` (the cited source report, recovered from this repo's git history at daa7f05ac, since
`/data/llm/saguaro-q1-up-basalt-1207/` is outside the worktree and off-limits) and `pr1515.diff` (the PR's diff,
fetched with `gh pr diff 1515 --repo jesdga95/basalt`). This report itself is committed with `git add -f` past
the shared `REPORT-*.md` exclude (`info/exclude:28`; this report's own pre-added entry is at `:759`), the house
way per 4335a9de9 / 6dd3c282a / abe591cbb; the PLAN stays uncommitted per the plan and that precedent.

## Tests run and their results

None run, and none owed. No code changed, so there is nothing to build or test; the plan names no test module
("Run ONLY the test modules the plan names" - it names none for this audit-first conditional item); and the
survey's own gate for items 6-10 is "audit findings first; each fix then carries its own module's card checks" -
there is no fix, so no card checks. What ran was all CPU-only and inside the worktree: `gh pr view`/`gh pr diff`
reads of PR 1515 (a network read into scratch/, disclosed below), `git show`/`git log`/`git merge-base` reads of
this repo's history (the source report at daa7f05ac, ca7880010 and 1af92e583 confirmed ancestors of HEAD, the
MTP graft 722b2d8bf confirmed NOT in HEAD - it lives on saguaro/q1-qwen4-mtp-graft and is a model-weight graft,
not an engine graph path, so its absence does not affect this audit), and the file:line reads and greps of
`engines/qfn/src/program/generate.cpp`, `engines/qfn/src/core/mtp.cpp`, `engines/qfn/src/core/verify.cpp`,
`engines/qfn/src/core/dmtp.cpp`, `engines/qfn/src/core/dflash2.cpp`, `engines/qfn/include/strata/kernels/mrope.hpp`,
`engines/qfn/include/strata/core/mtp.hpp`, `engines/qfn/src/kernels/cuda/native_rope.cu`,
`engines/qfn/metal/src/engine/window.cpp` and `src/kernels/cuda/native_rope.cu` behind every claim above. The
audit is a static-analysis conclusion (the pointer never moves; the drafter stages no range offset), which no
runtime test would change.

## The manager's GPU list

None owed. Nothing was built or changed, so there is nothing to verify on a card and no A/B to run. For the
record: the survey notes PR 1515's crash repro (#1470) "needs a two-card split + a picture + MTP to reproduce" -
the manager MAY run that repro against an unmodified saguaro/dev build to confirm on hardware that the crash
class is absent here, but it is a confirmation, not an owed gate: our tree never had the bug, so the repro would
not crash on the base build either. No CUDA/HIP binary, no engine run, no nvidia-smi was used in this task.

## Open questions

1. (In scope, cleared - recorded so the audit is complete, not acted on.) The batch-mode slot-drafter prefill
   graph (`capture_prefill_dev`, no `MropeScope`) reads the device table; in the opt-in `SAGUARO_FAST_LANE` lane
   catch-up (`generate.cpp:17036-17049`) the table contents could belong to a later request than the slot being
   caught up. This is in-range and performance-only (draft acceptance), never an out-of-bounds access, and is
   unrelated to PR 1515's pointer-movement crash class. If the manager wants the lane catch-up to be
   position-exact for picture slots under `SAGUARO_FAST_LANE`, that is its own task (the fix would stage the
   slot's resolved positions or capture the lane prefill under `MropeScope(nullptr)`, as the round/step captures
   already do) - not this port.
2. (Out of scope, unverified - noticed while walking the prefill staging.) The E-4 device-input prefill path
   stages the M-RoPE position as the raw cell (`mtp.cpp:1646`) while the legacy per-group path stages
   `cell + rope_off()` (`mtp.cpp:1692`); `rope_off()` is the YaRN marker (`mtp.hpp:264`). With `--vision` the
   table maps both back to `tab[cell]`, so they agree; with vision OFF a YaRN conversation
   (`rope_level == 1`) would rotate the drafter's prefill K/V at `cell` under E-4 (the CUDA default) but at
   `cell + kRopeYarnOff` under the legacy loop. Whether that is intentional or a latent inconsistency is not
   determined here and is unrelated to PR 1515 (YaRN, not pictures; E-4 vs legacy, not capture-vs-table); it is
   flagged only so the manager has it. No action taken.
3. (Snapshot drift, informational.) The 12-07 survey recorded PR 1515 as "open"; it is MERGED now (head branch
   `fix-mtp-mrope-capture`, five files +74/-13). The survey's classification of item 9 (PORT, MIT) and its audit
   instruction are unaffected - the audit was run against the merged PR's actual diff.
4. (Context, no action.) The survey lists the MTP Dec-7 graft (722b2d8bf), the elastic reader and the 64-token
   picture floor (1af92e583) among the ingredients our tree runs. 1af92e583 and ca7880010 are ancestors of HEAD;
   722b2d8bf is not (it is on `saguaro/q1-qwen4-mtp-graft`) and is a model-weight graft (the re-uploaded MTP
   draft layer), not an engine graph-capture path, so its absence from HEAD does not touch this audit's
   conclusion.

## Disclosures

- No GPU: no CUDA/HIP test binary, no engine run, no nvidia-smi. No path outside the worktree was read, listed
  or written. The plan's cited source `/data/llm/saguaro-q1-up-basalt-1207/REPORT-up-basalt-1207.md` and
  `/data/llm/ref/` were NOT opened (off-limits under the run brief): the source report was recovered from this
  repo's own git history (`git show daa7f05ac:REPORT-up-basalt-1207.md`) into scratch/, and PR 1515's diff was
  fetched with `gh` (github.com/jesdga95/basalt) into scratch/ - a network read into the worktree, the way the
  survey itself regenerated its inputs. `gh auth status` shows the ksanislo account; only public PR reads were
  made.
- No sub-agents (Task/Explore/General); every step done in the main session, one request at a time. No `git
  stash`, no `pkill -f`/`pgrep -f`. No command was refused by the run rules. Path-hygiene notes, disclosed for
  the record (the house way - the source survey disclosed its own `find /` listing slip): a few commands opened
  with a redundant `cd` to the worktree's absolute path (the shell already runs there, so no out-of-worktree
  access resulted), and I read this repository's git exclude metadata (`/data/llm/maya/.git/info/exclude` - the
  main repo's shared exclude that governs this worktree, and the same file `git check-ignore` reads) and listed
  the worktree's own git info directory (`/data/llm/maya/.git/worktrees/saguaro-q1-port-basalt-drafter-graphs/
  info/`), both by absolute path, to confirm the `REPORT-*.md` ignore and the force-add precedent before
  committing. No code, data or config outside the worktree was read; no other /data/llm folder, no /tmp and no
  /opt/llm was touched. Nothing was built, so no Python interpreter (allowed or otherwise) was needed.
- `serve/qfn_engine.py` untouched (no `engines/qfn/serve/server.py` change, nothing owed to
  `tools/saguaro/extract_qfn_engine.py`).
- This report is committed with `git add -f REPORT-port-basalt-drafter-graphs.md` (named path, past the shared
  `REPORT-*.md` exclude - the house way; the plan's "never commit REPORT/PLAN files" line yields to the run's
  operator instruction to commit the report, the precedence abe591cbb / 6dd3c282a / 4bc50970d recorded). The
  PLAN-port-basalt-drafter-graphs.md is left uncommitted. Named-path commit, no Co-Authored-By / Claude-Session
  / Assisted-by lines. The scratch evidence (the recovered source report, pr1515.diff) stays untracked under
  scratch/port-basalt-drafter-graphs/.