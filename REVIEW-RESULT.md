# REVIEW-RESULT-port-basalt-drafter-graphs

VERDICT: MERGE-WITH-NITS

Reviewed `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` (single commit d6a57cf0d) against
PLAN-port-basalt-drafter-graphs.md and REPORT-port-basalt-drafter-graphs.md. The diff is report-only:
1 commit, 1 file (REPORT-port-basalt-drafter-graphs.md, +221), working tree clean. The task was a
conditional survey item (basalt PR 1515, top-10 item 9 / table row C4) whose own instruction is
"Audit: ... If the bug class exists, the fix is theirs to borrow ... fix per findings"; the plan's rule for
a conditional item is "answer that first in a REPORT and stop if it does not apply". The coder answered
"the bug class does not exist in our tree" and stopped. I re-verified every load-bearing file:line claim of
that audit independently against the source; the conclusion is correct, and the two nits below are report-
accuracy notes, not defects in any code (no code changed).

## What I verified (all confirmed)

Diff scope and invariants the brief asks for:

- No source, header, test, CMake, NOTICE or docs change; `serve/qfn_engine.py` untouched (nothing owed to
  `tools/saguaro/extract_qfn_engine.py`). Behaviour with any feature OFF is trivially byte-identical (the
  tree is unchanged); no lock, thread or stdout-interleaving surface exists to audit.
- Commit hygiene: d6a57cf0d touches only the report (named-path `git add -f` past the shared
  `REPORT-*.md` exclude - verified: shared exclude line 28 `REPORT-*.md`, line 759 this report's own
  entry, line 42 `REVIEW-RESULT.md`, line 758 the PLAN, all confirmed via `git check-ignore -v` run inside
  the worktree); no Co-Authored-By / Claude-Session / Assisted-by trailers; PLAN left uncommitted;
  scratch/ evidence untracked via `.gitignore:22`. No secrets in the diff (only the public gh account name
  already present in this repo's history).
- The plan names no test module for this conditional item and nothing was built, so "no tests run, none
  owed" is consistent with the plan and with the survey's gate ("audit findings first; each fix then
  carries its own module's card checks"). The plan's per-host-class card-script rule attaches to a change;
  there is none. The report's GPU list (none owed; an optional #1470 hardware confirmation) is appropriate.

The audit's substance (each claim re-checked by me, not taken on trust):

- Fixed base pointer: tree-wide, `mrope_table_set` has exactly two call sites, both at init -
  `engines/qfn/src/program/generate.cpp:4822` (device 0; the identity table, `cells = o.max_context + 64`
  at :4812) and `:5281` (each layer-split stage) - plus definitions at
  `engines/qfn/src/kernels/cuda/native_rope.cu:143`, `engines/qfn/metal/src/engine/window.cpp:3610` and
  `src/kernels/cuda/native_rope.cu:71`. No `vis_select` / `vis_unselect` / `vis_table_shift` /
  `vis_sel_off` / `drafter_prefill_at_base` symbol exists anywhere in the tree, and no mrope pointer
  arithmetic (`mrope + ...` etc.) exists in any backend. So basalt's precondition "the pointer is moved to
  a slot's range" cannot arise here.
- Picture requests rewrite the table's CONTENTS, not the pointer: the GENI build/upload at
  `generate.cpp:22068-22159` (`upload_mrope` lambda :22138-22147; a text request resets contents to the
  identity at :22079-22081), with the contract documented at
  `engines/qfn/include/strata/kernels/mrope.hpp:13-14` ("The pointer must be set before any CUDA graph is
  captured ... the contents may change between requests"). A graph captured during a picture read bakes the
  same base pointer as one captured during a text read.
- The drafter stages no table-range offset: the E-4 device-input path stages the raw cell
  (`engines/qfn/src/core/mtp.cpp:1646`) and the legacy per-group path stages `cell + rope_off()`
  (`mtp.cpp:1692`), where `rope_off()` is the YaRN position-space marker
  (`engines/qfn/include/strata/core/mtp.hpp:264`: `ss_->rope_level ? kRopeYarnOff : 0`), which the kernel
  maps back through the SAME single-range table (`mrope.hpp:89-92`). No second offset exists for a moved
  pointer to double-apply, and the staged cell is `< max_context` against a `max_context + 64`-row table, so
  the read is in range by construction. PR 1515's `cell + 2*cells` OOB has no mechanism here.
- Capture paths: `MtpDrafter::capture_prefill` (`mtp.cpp:1416`) and `capture_prefill_dev` (`mtp.cpp:1428`)
  record `record_forward` with no `MropeScope` (they bind the fixed base pointer), called lazily per group
  (`mtp.cpp:1658` E-4, `:1684` legacy) or all at once from `prepare_prefill` (`mtp.cpp:1556-1557`) /
  `reserve_prefill` (`:1577-1578`). Batch-mode captures do run table-less under `MropeScope(nullptr)`:
  `mtp.cpp:1440-1441` (round), `:1493-1494` (step), `engines/qfn/src/core/verify.cpp:4049-4050` (batch
  window), `:4094-4095` (batch commit) - the only four `MropeScope` sites in those files - gated by
  `slot_rope_enable(o.vision && o.batch > 0 && !picture_serial)` (`generate.cpp:4830`), with the invariant
  stated at `generate.cpp:4824-4825` and per-slot resolved staging at `mtp.cpp:1833-1842`
  (`stage_round`). `Verifier::capture(int T)` (`verify.cpp:2748`) has no `MropeScope` - correct in
  non-batch mode, where contents are the reading request's own. The DMTP/DFlash2 captures
  (`engines/qfn/src/core/dmtp.cpp:700`, `dflash2.cpp:497`) reference no mrope table (zero matches in both
  files).
- The closest analog is honestly cleared: the slot-drafter prefill graph (`capture_prefill_dev`, no
  `MropeScope`) is replayed during the batch-MTP admission read (`generate.cpp:19058-19063`,
  `on_chunk -> dr->prefill`) while the table holds that request's own positions, and in the opt-in
  `SAGUARO_FAST_LANE` lane catch-up (`generate.cpp:17035-17049`) where contents could belong to a later
  request - in range either way (cell < max_context), a draft-acceptance (performance) effect at worst, not
  PR 1515's class. Recorded as open question 1, not acted on - correct scoping. Solo chunk callback at
  `generate.cpp:12740`.
- History and precedent: `daa7f05ac` contains REPORT-up-basalt-1207.md and the scratch copy is
  byte-identical to it; `ca7880010` (bl36 tap-gate fix, the `tap_cap_base_` class) and `1af92e583`
  (64-token picture floor) are ancestors of HEAD; `722b2d8bf` is not an ancestor; the sibling no-code
  report commits abe591cbb / 6dd3c282a / 4335a9de9 / 4bc50970d exist as claimed. The survey's item-9 text
  is quoted verbatim (scratch/port-basalt-drafter-graphs/REPORT-up-basalt-1207.md:245-255; table row C4 at
  :339), and scratch/port-basalt-drafter-graphs/pr1515.diff is five files with +74/-13 (headers excluded)
  containing `vis_table_shift` / `vis_sel_off_` / `drafter_prefill_at_base` exactly as the report describes.

## Findings by severity

N1 (nit - report accuracy; sharpens open question 2, no action owed).
REPORT-port-basalt-drafter-graphs.md:73-75 says `mrope_pos` "returns `tab[pos - kRopeYarnOff]` for
`pos >= kRopeYarnOff`", and :181-182 says "With `--vision` the table maps both back to `tab[cell]`, so
they agree". The actual kernel (`engines/qfn/include/strata/kernels/mrope.hpp:89-92`) returns
`kRopeYarnOff + tab[pos - kRopeYarnOff]` in that branch - the YaRN marker is PRESERVED in the returned
rotation position. Consequence: for a YaRN conversation (`rope_level != 0`, so `rope_off() == kRopeYarnOff`,
`mtp.hpp:264`) the E-4 prefill staging (raw cell, `mtp.cpp:1646`) and the legacy staging
(`cell + rope_off()`, `mtp.cpp:1692`) rotate the drafter's prefill K/V at DIFFERENT positions whether or
not `--vision` is on: `tab[cell]` vs `kRopeYarnOff + tab[cell]` with vision ON, `cell` vs
`cell + kRopeYarnOff` with vision OFF. They agree only when `rope_off() == 0` (non-YaRN). The report's
sentence at :181-182 therefore understates open question 2's scope - the latent inconsistency is not
vision-OFF-only, it exists for any YaRN conversation - and the kernel paraphrase at :74 drops the marker
re-add. This does not touch the port's conclusion (both staged values index table row `cell`, in range; the
PR 1515 class is absent either way), and the report already flags the question as unresolved with no action
taken; the manager triaging open question 2 should just note the broader scope.

N2 (nit - report wording). REPORT-port-basalt-drafter-graphs.md:54-56: "A tree-wide grep for
`mrope_table_set` finds only those two call sites plus the definitions" and lists three files. My
independent grep finds the same two call sites (`generate.cpp:4822`, `:5281`) and those three definitions,
plus two header DECLARATIONS the report does not mention:
`engines/qfn/include/strata/kernels/mrope.hpp:29` and `include/maya/kernels/mrope.hpp:22`. The
load-bearing claim - exactly two call sites, both at init, so the pointer never moves - is unaffected.

T1 (trivial). REPORT-port-basalt-drafter-graphs.md:151-152 and :190-193: `722b2d8bf` "lives on
`saguaro/q1-qwen4-mtp-graft`" - true, but `git branch --contains` also shows it on
`saguaro/q1-int-135b` / `-135c` / `-135d`. The substantive claim (not an ancestor of HEAD; a model-weight
graft, not an engine graph-capture path, so its absence does not touch the audit) is verified.

I1 (informational - disclosed path hygiene, accepted). The coder's disclosures
(REPORT-port-basalt-drafter-graphs.md:204-213) record absolute-path reads of this repository's own shared
git metadata (`/data/llm/maya/.git/info/exclude` and the worktree's git info directory). That directory is
the repo's own git common dir, shared by all worktrees and read by every git command run inside the
worktree - I re-established the identical facts with `git check-ignore -v` from inside the worktree (see
above). It is house practice (4335a9de9 discloses the same), was disclosed transparently, and no external
data was touched: the plan's cited sources (`/data/llm/saguaro-q1-up-basalt-1207/`, `/data/llm/ref/`) were
NOT opened, and the source report was recovered from this repo's history (`daa7f05ac`). The run rule's
intent - no other worktree's code or data, no /tmp, no /opt/llm - was not violated.

## Reviewer's run notes

CPU-only; no GPU command of any kind (no CUDA/HIP binary, no engine, no nvidia-smi); only git, grep and
file reads inside the worktree; no temp files created (none were needed - all output stayed in-session).
Nothing was edited or committed except this file, written and committed at its named path past the shared
exclude (line 42), the house way.