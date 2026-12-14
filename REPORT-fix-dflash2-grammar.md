# REPORT-fix-dflash2-grammar - I3 (DFlash2 + grammar slowdown, ik_llama #3116; #3139 repack audit)

Run of 2026-12-14 on branch `saguaro/q1-fix-dflash2-grammar` at `bb4060d8ad` (saguaro/q1-int-1310a =
1.3.10-beta.1). Static audit per PLAN-fix-dflash2-grammar.md, the first item of
REPORT-up-forks-1213.md §4 item 7. No GPU of any kind, no sub-agents, relative paths only, scratch
under `scratch/`.

## Verdict

**DOES-NOT-APPLY - no code.** The upstream fix has nothing to land on in this tree:

1. **#3116 (grammar applied once on the grammar-first path + grammar checked in logit order when
   top_k leads): the tree has no grammar path at all.** There is no grammar stage to apply once or
   many times, and no grammar check whose order could be wrong.
2. **#3139 (do not repack the DFlash2 selector tables): the tree already does not repack them.**
   The selector codebooks are uploaded verbatim once at load and read in place by the select kernel
   on every draft round. The audit's answer is "no repack per use exists" - the state #3139 wants.
3. **The tap half (#3103) is ALREADY-HAVE**, re-verified below.

Per the plan's rule ("if we already have it or it cannot apply, REPORT verdict DOES-NOT-APPLY with
file:line evidence, no code"), there is no port, no switch, no NOTICE.md credit and no off-card test
owed.

## How the source item was read

The plan cites `/data/llm/saguaro-q1-up-forks-1213/REPORT-up-forks-1213.md` lines 282-288. That path
is another `/data/llm` folder - outside this worktree and forbidden to read under the run brief, so
the copy step was done from this repo's own git history instead: the report is committed on the
up-forks-1213 branch lineage (`0a22a7d0aa`, the fixup of `71e8601b39`). Recovered with
`git show 0a22a7d0aa:REPORT-up-forks-1213.md > scratch/fix-dflash2-grammar/REPORT-up-forks-1213.md`
and read in full for this item: the §3.1 I3 row (line 206), the §4 item 7 brief (lines 282-288,
identical to the plan's excerpt), the ALREADY-HAVE/AUDIT tallies (lines 231-232) and the §9 card
item 7 (line 333). The working copy stays uncommitted under `scratch/` (gitignored, .gitignore:22).

## Audit part 1 - the grammar side: there is no grammar

The upstream slowdown class is "DFlash2 decode WITH A GRAMMAR was slow - a per-step grammar re-apply
or a wrong-order check". Every grammar surface of this tree was swept:

- **Zero grammar references in the serving layer.** `grep -rniE "grammar|gbnf"` over
  `serve/ engines/ src/ tools/ tests/ bench/` (code files) hits exactly two files, both the
  lookup-drafter gate and its test: `engines/qfn/include/strata/spec/suffix_drafter.hpp:35-38`
  ("This tree has no grammar-carrying requests; the gate keeps the port's shape") and
  `engines/qfn/src/spec/suffix_drafter_test.cpp:149/:158`. `serve/*.py`: zero hits.
- **The engine's one grammar-shaped gate is hardwired vacuous.** The batch pump calls
  `SuffixDrafter::replaces_launch(m, k, rows, trust, false)` - the `grammar` argument is the literal
  `false` at `engines/qfn/src/program/generate.cpp:18901-18902`. Nothing can ever make it true.
- **The sampling chain has no grammar stage.** `engines/qfn/src/kernels/cuda/sampler.cu:1-3`:
  "penalties -> top_k -> top_p -> min_p -> temperature -> pick", and
  `SamplerParams` (`engines/qfn/include/strata/kernels/sampler.hpp:15-30`) carries no mask/grammar
  field; the only logit-level constraint is the optional additive `logit_bias` array (:28, "-inf
  bans"), applied inside the one `score` evaluation per token - never re-applied per step. The
  request-level bias API (`serve/logit_bias.py`, `serve/qfn_engine.py:1999`) is parsed once per
  request and uploaded once; no parser feeds constraints back into sampling.
- **Structured output is prompt guidance + post-generation validation, explicitly not constrained
  decoding.** `serve/frontend.py:607-617` (`_json_format_note`: "the model is told to answer in
  JSON ... nothing checks it against the schema"), `serve/response_schema.py:1` ("Bounded,
  post-generation JSON Schema validation. This is not constrained decoding."),
  `docs/RESPONSES.md:168` ("validate-before-publish, not token-level constrained decoding").
  `serve/loop_guard.py:244-258` (the plan's other "grammar side" anchor) only raises
  repetition_penalty/penalty_last_n for a looping request - a repetition guard, not a constraint.
  `serve/ernie55_encoding.py:253` documents `tool_choice` as ignored for the same reason.
- **Native GBNF constrained decoding is a triaged LATER, n/a.**
  `docs/triage/TRIAGE-upstream-prs-20261124.md:140` (#856).

So "grammar applied once per step?" answers itself: there is no grammar application per step, hence
no re-apply multiplier. And "checked in logit order when top_k leads?" has no object: no grammar
check exists in any of the three sampler implementations (split default, one_block, the
SAGUARO_OLD_SAMPLER reference). For the record, the top_k selection itself is already in logit
order where the anchor points - `engines/qfn/src/kernels/cuda/sampler.cu:342-344` ("descending by
value, ties to the lower index, which is the order the top_p cut below is defined over"), the
no-candidate sentinel mapped to 0 at the output site (:378, the C1 anchor) - so even the shape of
the upstream rule is already satisfied by the selection order.

Anchor disambiguation: the item's "sampler.cu:282-378" is `engines/qfn/src/kernels/cuda/sampler.cu`
(the report's own C1 anchors :184 greedy / :269 cluster resolve in that file, not in the main tree's
`src/kernels/cuda/sampler.cu`); both were checked anyway - the main-tree sampler's radix-select
top-k (`src/kernels/cuda/sampler.cu:232-399`) ranks by penalised score, ties to the lower index,
and carries no grammar stage either.

## Audit part 2 - the DFlash2 selector tables: no repack per use (#3139)

Upstream #3139: "do not repack the DFlash2 selector tables". Both drafters that carry a candidate
selector were traced from pack to kernel:

- **DFlash2 (`engines/qfn/src/core/dflash2.cpp`)**: the predecessor/successor codebooks are shape-
  gated at load (:246-250) and uploaded verbatim once - the Q4_0 codebooks take a plain cudaMemcpy
  and "stay in block order (the select kernel reads them row by row)" (:279-280), the bf16 codebooks
  the same (:286-289); neither goes through the q8/q4 weight tiling the matrices get (:275-285).
  Every draft round, `df2_select` is handed the raw `blob_ + off` pointers (:625-629) and is a pure
  kernel launch (`engines/qfn/src/kernels/cuda/dflash2.cu:992-998`); `select_kernel` reads the
  codebooks in place, value by value (bf16 rows :775, Q4 rows through `q4row_at` :753-759/:774).
  No conversion exists at load or per use.
- **DMTP (`engines/qfn/src/core/dmtp.cpp`)**: the same two codebooks are queued as raw bytes
  (:438-444, `p.raw`/`p.raw_bytes`) and uploaded with a verbatim cudaMemcpy at load (:506); the
  draft round likewise calls `df2_select` with direct `blob_ + off` pointers (:690-692).
- The per-round graph is captured once per row count (`capture`, dflash2.cpp:637-669) and replays
  the same in-place reads; the dynamic-vocab-band `idx_map`/`dvocab_` tables are set up once at
  drafter bind (:364-389), not rebuilt per round.

Verdict for #3139: **the tree is already in the state the upstream fix wants** - no selector-table
repack at load or per use. Nothing to change.

## Audit part 3 - the tap half (ALREADY-HAVE, re-verified)

`engines/qfn/src/kernels/cuda/dflash2.cu`: the grouped dynamic 2-tap convolution `conv_kernel`
(:35-50, the comment at :35), `tap_rows_kernel` (:812-819), `tap_gr_kernel` (:821-833) and the
`df2_tap_gr` launch (:837-842) - all present, as the source report's ledger recorded. No action.

## What changed

No files. The tree is byte-identical to the base `bb4060d8ad`; the only artifact written is this
report (plus the uncommitted working copy of the source report under
`scratch/fix-dflash2-grammar/`).

## Tests run

None. The plan names no test module (it is a static-audit item; the "off-card test where one can be
written" clause attaches to the port branch, and there is no port). Every claim above is a
file:line read or a zero-hit grep, both reproducible at this base.

## Card test owed

None. No code changed, so there is nothing to measure; the up-forks report's conditional card item
(§9 item 7: "dflash2+grammar decode tok/s on agent-shaped (tool-call grammar) workloads, before/
after the grammar-once fix (if ported)") is discharged by this verdict - there is no fix to apply
and, the tree having no grammar, no agent workload here exercises one. The manager's list for this
task: empty.

## Open questions

1. **If native GBNF constrained decoding is ever taken (#856, triaged LATER), this audit's premise
   changes with it** - the grammar-once and logit-order rules would then have real objects to land
   on, and the sampler chain (no grammar stage today) would need the stage added in the upstream
   shape. Recorded so a future #856 port does not read this verdict as "verified fast".
2. The audit read the source item from the git-history copy of REPORT-up-forks-1213.md (the
   original path is outside the worktree under the run brief). The plan's excerpt and the recovered
   §4 item 7 are identical, so the scope risk is nil; disclosed for the record.

## Constraints honored

No GPU of any kind (no CUDA/HIP binary, no engine, no nvidia-smi); nothing outside the worktree
read, listed or written (the source report came from this repo's git history; the shared exclude was
queried through `git check-ignore`, not read); relative paths only; no `cd`, no `git stash`, no
`pkill -f`/`pgrep -f`; scratch only under `scratch/`; no sub-agents; no questions asked.