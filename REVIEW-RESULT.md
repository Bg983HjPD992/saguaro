VERDICT: MERGE

# REVIEW-RESULT - fix-dflash2-grammar (the I3 DFlash2 + grammar item, up-forks-1213 §4 item 7)

Reviewed `git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` (1 commit, 57cb105ccf; 1 added file,
REPORT-fix-dflash2-grammar.md +145; no code) read-only against PLAN-fix-dflash2-grammar.md and
REPORT-fix-dflash2-grammar.md. The report's DOES-NOT-APPLY verdict is correct: the tree has no grammar path
for #3116 to land on, the selector tables are already unpacked for #3139, and the tap half is present. Every
load-bearing claim was re-verified against the tree this run and reproduces; nothing blocks.

## The three audit answers, re-checked

1. **Grammar-once + logit-order (#3116): no grammar path exists, as claimed.** `grep -rniE "grammar|gbnf"`
   over serve/ engines/ src/ tools/ tests/ bench/ code files hits exactly the two files the report names -
   engines/qfn/include/strata/spec/suffix_drafter.hpp:35-38 ("This tree has no grammar-carrying requests")
   and engines/qfn/src/spec/suffix_drafter_test.cpp:149/:158. The engine's one grammar-shaped gate is
   hardwired vacuous: `replaces_launch(m, k, plan_limits.rows, policy.lookup_rate(m) >= 0.90, false)` at
   engines/qfn/src/program/generate.cpp:18901-18902. The sampling chain has no grammar stage
   (engines/qfn/src/kernels/cuda/sampler.cu:1-3, penalties -> top_k -> top_p -> min_p -> temperature -> pick)
   and SamplerParams carries no mask/grammar field (engines/qfn/include/strata/kernels/sampler.hpp:15-30;
   the only logit-level constraint is the additive `logit_bias` at :28). Structured output is prompt guidance
   plus post-generation validation exactly as described: serve/frontend.py:607-617 ("nothing checks it against
   the schema"), serve/response_schema.py:1 ("This is not constrained decoding."), docs/RESPONSES.md:168
   ("validate-before-publish, not token-level constrained decoding"), serve/loop_guard.py:244-258 (raises only
   repetition_penalty/penalty_last_n), serve/ernie55_encoding.py:252-253 (tool_choice ignored). Native GBNF is
   triaged LATER/n-a (docs/triage/TRIAGE-upstream-prs-20261124.md:140, #856). The report's top_k
   logit-order claims also reproduce - engines/qfn/src/kernels/cuda/sampler.cu:342-344 ("descending by value,
   ties to the lower index, which is the order the top_p cut below is defined over") and the :378 no-candidate
   sentinel mapped to 0 - and its anchor disambiguation checks out: the C1 anchors :184 (greedy) and :269
   (cluster) resolve in that engines/qfn file, not the main tree's src/kernels/cuda/sampler.cu, whose
   radix-select top-k (src/kernels/cuda/sampler.cu:232-399) ranks by penalised score, ties to the lower
   index, and likewise carries no grammar stage. So "grammar applied once per step?" and "checked in logit
   order?" both have no object, and the upstream rule's shape is already satisfied where an anchor points.
2. **Selector repack (#3139): none at load or per use, as claimed.** DFlash2 (engines/qfn/src/core/dflash2.cpp):
   the predecessor/successor codebooks are shape-gated at load (:246-250), the Q4_0 codebooks take a plain
   cudaMemcpy and "stay in block order (the select kernel reads them row by row)" (:279-280), the bf16
   codebooks the same (:286-289), and neither goes through the q8/q4 tiling the matrices get (:275-285).
   Every draft round `df2_select` is handed raw `blob_ + off` pointers (:625-629) and is a pure kernel launch
   (engines/qfn/src/kernels/cuda/dflash2.cu:992-998) whose select_kernel reads the codebooks in place value by
   value (q4row_at :753-759, the Q4/bf16 read branches :774-775). DMTP (engines/qfn/src/core/dmtp.cpp) is the
   same shape: raw queue :438-444, verbatim cudaMemcpy at load :506, direct `blob_ + off` pointers per round
   :690-692. The per-round graphs capture once (:637-669) and the dynamic-vocab-band tables are set at bind
   (:364-389), not rebuilt. The tree is already in the state #3139 wants.
3. **Tap half ALREADY-HAVE, re-verified:** dflash2.cu:35-50 (grouped dynamic 2-tap conv_kernel), :812-819
   tap_rows_kernel, :821-833 tap_gr_kernel, :837-842 df2_tap_gr - all present as the ledger recorded.

## Provenance

The plan cites a source report outside the worktree; the coder recovered it from this repo's git history
instead and disclosed the substitution. Verified: 0a22a7d0aa is the fixup of 71e8601b39 (git log), its
REPORT-up-forks-1213.md §4 item 7 (lines 282-287) is byte-identical to the plan's excerpt (diff clean this
run), the §3.1 I3 row is at :206, the ALREADY-HAVE/AUDIT tallies at :231-232, and the §9 card item 7 at :333 -
conditional ("if ported"), so discharging it with a no-port verdict is sound. The scratch working copy
(scratch/fix-dflash2-grammar/REPORT-up-forks-1213.md) is present, uncommitted and gitignored (.gitignore:22
`scratch/`), exactly as the report states; no scratch or root-level note beyond the required report is
committed, per the plan's work-file rule.

## Brief checklist

- **Correctness:** no code in the diff, nothing to be wrong. **Feature-OFF byte-identical:** trivially met -
  `git diff --name-status` over the range is a single `A REPORT-fix-dflash2-grammar.md`; the tree is otherwise
  byte-identical to the base bb4060d8ad.
- **Locks / threads / stdout interleaving:** no new surface (no code).
- **Generated file:** serve/qfn_engine.py is not in the diff, so the source+generator rule is moot.
- **Tests:** the plan names no test module - its "off-card test where one can be written" clause attaches to
  the port branch, and there is no port - so nothing was run here and none is owed; the report says the same.
  Every claim is a file:line read or a zero-hit grep, both independently reproduced this run (the greps and
  ~30 line-range reads above). No GPU of any kind was touched by the coder or by this review.
- **Paths / secrets:** the only /data/llm path in the diff is the report's disclosure of the source item's
  original location (not read); the shared exclude was queried through `git check-ignore`, not read. No
  secrets, no keys.
- **Commit hygiene:** 57cb105ccf adds exactly one file and carries no attribution trailers (grep for
  Co-Authored-By / Claude-Session / Assisted-by / Signed-off: clean). The force-add was necessary and honest:
  the shared info/exclude ignores `REPORT-*.md` (:28) and pre-names this very file (:1267, confirmed via
  `git check-ignore --no-index`), matching the commit message and the house precedent (bb4060d8ad,
  26bd523975). The commit message's file:line citations were spot-checked and agree with the report.

## Findings

NIT-1 (cosmetic, REPORT-fix-dflash2-grammar.md:62): the citation "serve/ernie55_encoding.py:253 documents
tool_choice as ignored" points at the sentence's second line; the statement starts at :252 ("options.tool_choice
is ignored: it is an inference parameter enforced by") and spans :252-253. No action needed.

No MEDIUM or higher findings. The verdict, the evidence, the no-test / no-card-test reasoning and the two open
questions (a future #856 GBNF port would change the premise - the verdict must not be read as "verified fast" -
and the provenance disclosure) all stand as written.

## GPU tests left to the manager

None. No code changed, so there is nothing to measure, and the tree's only card item for this task - the
up-forks §9 item 7 "dflash2+grammar decode tok/s ... (if ported)" - is discharged by the no-grammar / no-port
verdict. The manager's list for fix-dflash2-grammar is empty, as the report states.