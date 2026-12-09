# REVIEW-RESULT - c136-changelog-draft (draft the 1.3.6 CHANGELOG section)

**Verdict: MERGE-WITH-NITS** - the draft is accurate, complete against every source I could reach, and correctly
flagged where it must not promise; one review-passed 1.3.6 entry is missing a line (MEDIUM-1, bl20's elastic
K/V under `--tp`) and one exclusion's stated reason is contradicted by the tree (LOW-1, port-idx-fp16-rope-lazy's
`SAGUARO_ROPE_TABLE_LAZY`). Add the bl20 line (or document its exclusion) before the section is published; the
verdict is conditioned on that. Everything else: nits and infos.

## Scope

The brief's range `ec20e9978..HEAD` carries 354+ fast-forward commits (ple-auto-oom, ple-auto-oom2, the rc2..rc5
releases) already reviewed and recorded elsewhere - the convention the two previous reviews in this tree set. This
task's own work is `d4762a34c..HEAD` (= `release/1.3.5`, tag `v1.3.5-rc5`, the plan's base): two commits, two
files - `docs/CHANGELOG-1.3.6-DRAFT.md` (231c3c9d2, new, 90 lines) and `REPORT-c136-changelog-draft.md`
(1ab1207fe, 91 lines). Docs only: correctness-of-code, feature-OFF byte identity, locks/threads/stdout and the
generated-file rule are N/A or vacuously satisfied (`serve/qfn_engine.py` untouched - `git diff --name-only
d4762a34c..HEAD` is the two files and nothing else). The plan names no test modules; the report's "tests run:
none, docs-only" is right; no GPU work was done or is owed from this task, so nothing is carried to the manager's
card list from it.

## What was verified (rather than trusted)

**Method claims.** The plan's source list `/data/llm/logs/opencode-dev/plans/q1/CARD-BATCHES.md` has no copy in
the worktree and no git copy anywhere (`git log --all -- '**/CARD-BATCHES.md'` empty; `rc135-cardplan`'s report
records the same finding at its REPORT-rc135-cardplan.md:19) - the substitution is forced, and disclosed. The
substitute `INT-136-LIST.md` is real: `saguaro/q1-int-136:INT-136-LIST.md` at 2f38b3774, 109 branches in the
merge list, and **all 109 branch tips exist locally** (checked one by one with `git rev-parse --verify`) - the
plan's "list any branch you could not find" is genuinely empty. The 618 local `saguaro/q1-*` branches and the
112-branch final set (109 + `glm-mortar-slowload` + `ple-locked-double-count` + `gate-mac-setsid`) check out
against the coder's own scan artifacts under scratch/ (list109.tsv/final_set.tsv/passed_now.tsv, gitignored).
Per the plan's command, `git diff release/1.3.5...saguaro/q1-<task> -- CHANGELOG.md` yields a 1.3.6 line for only
a handful of branches (most are based older); the report's stated method (CHANGELOG diff + REPORT + SETTINGS diff
per branch, then shipped-vs-new symbol greps) is the only workable one and its outputs match what I re-derived.

**Draft content.** Every section's lines were traced to a branch and spot-checked against the branch's own
CHANGELOG line, REPORT and code - all resolved:
- L15/L16 (glm-mortar-slowload): the branch's own CHANGELOG line is near-verbatim; the extra
  `CanUseHostPointerForRegisteredMem` sentence matches the branch's code behavior (its REPORT-glm-mortar-slowload.md:85,
  the check skipped in HIP builds) and its wording source `nits-136-b` carries the same detail (its CHANGELOG.md +
  REPORT-glm-mortar-slowload.md); the host name (mortar) is stripped per the plan; numbers 91 GB / 69 GB / 100-400
  MB/s / ~84-of-96 / 1200 s / 20 s / 10% all match.
- L19 (ple-locked-double-count): matches the branch's 1.3.6 line (verified in the prior round's review).
- L22/L55 (u92b-ik2-port): near-verbatim from the branch's CHANGELOG (1024 characters; max(1.5 GB, 3%); 1/32 down,
  1/8 after four; `win_pin_plan.hpp` CPU-tested; "the fleet is Linux").
- L20/L21/L23-L30: symbols confirmed in their branches - `finish_reason` (finish-length-check), head-shard gather
  + DSpark (bl5), granule grant (k4b), PR #1545 (port-glm-hc3-deadlock), `MAYA_GLM_DEMOTE`/`MAYA_GLM_ADMIT` + #960
  (port-maya-960), `--ssd-expert-cache-mib`/`--ssd-expert-cache-headroom-mib`/`--drop-expert-pages` + basalt 1781
  (port-mmap-page-bound), `q4_mtp_reserve.hpp` + start ladder (port-strata-mtp-vram), `SAGUARO_GR_EXPF_GATES` +
  #1580 (port-basalt-gate-expf), `table_home`/`gemm-autotune` (int134b-bl38fix).
- Speed L34-L49: `SAGUARO_PRIORITY_LOW_MIN_SHARE` default 0.25 (p4); `SAGUARO_GLM_IDLE_PREFETCH` (x8); preallocated
  park buffers (s8); `SAGUARO_DS4_LAYER_YIELD` + #1390; +34/63% + #1432 (port-hy4-lend - the report's own title
  carries the figures); `SAGUARO_DS4_GRAPHS` + #1590; `SAGUARO_GU_NT512`; `SAGUARO_MTP_HEAD2`; `SAGUARO_SPEC_CAL`/
  `SAGUARO_SPEC_DRAFT_RULE` + the 0.35/0.65 blend (port-basalt-draft-costing); `SAGUARO_GLM_LOOKUP` + #1166 +
  `restart()`/`same()`; 8-grams (bs1p5); `tools/ds4/requant_q6k.py` (x11); the whole L49 opt-in bundle
  (`SAGUARO_GLM_CPU_PIN_1S`, `SAGUARO_GLM_X3_OVERSUB`, `DS4_HC_MSN`/`ROUTE_WARP`/`X_EARLY`/`PUB_FOLD`/`KV_ONE`/
  `FIN_FOLD`, #1446/#1461/#1462/#1463) all present in pr-take-4's src/ and docs; `SAGUARO_BURST_WIDE` + the 16-row
  cap (burst-b2); `SAGUARO_BASINKV` (port-poly-basinkv).
- Platform: gfx90a + the UTF-8 `product_name` fallback + #1449 (pr-take-4); the merged bl46+bl47 AMD line's
  switches (`SAGUARO_IK2_RDNA_PF` 0/1/2 default 2, `_AT` default 1, `_IQ`, `_PF_Q` default 9) match bl47's code
  comments and report; `SAGUARO_IK2_LANE_TUNE`/`_WAIT` (bl49); #941 (port-maya-941-metal); sm_60 + P100 +
  `docs/P100-TESTING.md` (p100-sm60); `saguaro q8 rows sm61:` every 8192 takes, 2..8 rows (s1-p40-qfn-rows);
  `SAGUARO_MMQ_DP4A` + q8_1 (s4-p40-read-path).
- Tools: the 4x T4 figures (12 -> 23, 15.7 -> 26.4, 16.9 -> 31, ~5% slower 32K) match ds4-ep-setup's report
  verbatim with the host name stripped; `--models-dir` find-models (i4-setup-find-models); 148 MiB / under 1 GiB /
  under 5% busy + `--bench-anyway` (i4-bench-quiet, near-verbatim); the s3 levers + `docs/S3-9070-CPU-LANE.md`.
- The flagged q36 block (L81-90) is correct and the report's top open question is real: the 1.3.0 removal line
  exists (release/1.3.5 CHANGELOG.md:275 "Removed: the earlier Qwen4 engine (the q36 runtime driver) and with it
  the Qwen3.6-35B-A3B (qwen35moe) path"); the q36 branches and x13 are all based on c13dfb561, which carries
  `engines/qfn/src/qwen35/q36_engine.cu`, `include/strata/qwen35/session_file.hpp` and `tools/qwen35/*` - all
  GONE from release/1.3.5, so merging them would resurrect the removed path. The split of x13 into the flagged
  block (the `SAGUARO_Q36_STAGED_TILES` q36 MMQ part, which touches q36_engine.cu) and the Speed section (the
  `SAGUARO_STREAM_STAGE` general part, which lives in stage_copy.hpp/expert_source/prefill - general-engine files)
  is the right cut; only x13 in the whole set carries the switch.
- Plan conformance: grouping is fixes -> speed -> platform (Windows/AMD/Mac/P40) -> tools, as the plan orders;
  one line per change; switch names + defaults throughout; numbers only where a branch states them (each checked);
  no task names, host names or agent jargon in the body (sweep clean; the meta-note L3-11 is marked as not part of
  the release notes); no absolute paths or secrets in the draft. The report's single out-of-worktree path mention
  (REPORT:24, the plan's own source path) is prose disclosure, the house-accepted shape - the folder was not
  opened.

**Exclusions spot-verified against release/1.3.5** (the "already shipped" class, the riskiest to get wrong):
i6 `pre_rewrite` (1.3.5 gguf_meta.h:70-71 carries the qwen4->qwen35 rewrite); f10's fetch pool
(session_dir.hpp/.cpp/_test carry `submit_fetch`/`fetch_loop`); f11 (CHANGELOG.md:205 "A request naming another
model is never answered by the loaded one (F11)"); p126a's terminal Monitor (CHANGELOG.md:1128+); p124y2's
`external_kv` retain() refusal (conversation_cache.hpp:362, :373-384); port-maya-1045's store size classes
(ds4_store.hpp carries `held_bytes`/`by_count`/`slot_bytes`/`classes()` and the whole-4096-byte-page slot text);
x7b (CHANGELOG.md:236-237 "GLM batched rows (X7/X7B, off unless SAGUARO_GLM_ROWS_ELASTIC=1)"); pr1225
(`SAGUARO_PREFILL_FAST_DEQUANT` in the CHANGELOG; the branch's residual vs 1.3.5 is docs/SETTINGS.md only);
mp5-metal-yarn, u92b's sub-items, int134b-repeatable-env (its code commit 33e11cb66 IS an ancestor of
release/1.3.5; the branch's 3-dot diff is REPORT/REVIEW only); ik3-inkling-64k-oom-hip (CHANGELOG.md:110 carries
the shipped 64K-crash fix - the report's "ik3 (shipped)" is right). The eight report-only/script-only branches
(port-basalt-glm-kv-int8, port-basalt-drafter-graphs, port-basalt-sizing, port-poly-qwen4-fusion,
port-strata-mixed-pack-t4, port-strata-dflash2-hip, port-poly-hip-gdn-scan, port-poly-indexer-tiled) carry no
engine code - no line needed; their verdicts (ALREADY-HAVE / not-applicable / card-script-only) were read and
agree.

**Hygiene.** Two task commits, each a named-path single file; author and committer Ken Sanislo on both; zero
attribution trailers; PLAN-c136-changelog-draft.md untracked and uncommitted (shared exclude line 914); the REPORT
force-added past the shared exclude (line 915, `git check-ignore -v` confirmed) the house way; scratch/ ignored
(.gitignore:22) and held the scan artifacts; `serve/qfn_engine.py` untouched; no GPU of any kind (nothing built);
relative paths only.

## Findings

### MEDIUM-1 - bl20-ds4-elastic-tp: a review-passed 1.3.6 entry with its own CHANGELOG line is missing from the draft

`docs/CHANGELOG-1.3.6-DRAFT.md` has no line for it (the Fixes section L13-30 and the whole file carry nothing on
elastic K/V under `--tp` - grepped `MXFP4|even.split|two-card|loan guard|1M config|carves`: zero hits; the only
"elastic" mention, L23, is k4b's granule hang). But the branch qualifies on every criterion the plan and the
report's own method set: it is #44 on the INT-136-LIST merge list (saguaro/q1-int-136:INT-136-LIST.md), its review
passed (tip fed439df1, "REVIEW: bl20-ds4-elastic-tp - MERGE-WITH-NITS"), and its work is NOT in 1.3.5
(`src/ds4/ds4_elastic_group.hpp` absent from the release/1.3.5 tree; `el_group_take_refusal` absent from
release/1.3.5:src/ds4/ds4_model.cu; the 3-dot diff carries 5 code commits, +622/-13 over 9 files). The branch even
carries the changelog line itself - its CHANGELOG.md adds under its unreleased section (the hunk at :91-103 on the
branch): "DeepSeek: elastic K/V reaches a tensor-parallel group (`--tp`), so an eligible two-card config no longer
carves every conversation's whole context at load ... (`DS4_ELASTIC_CONV`, on by default) ... a group qualifies
when its members split evenly and its layers are GGUF MXFP4 with one class ... an uneven or EXL3 group's caches
stand whole as before, and one GPU is untouched." The draft's own convention includes card-runs-owed features
(L37, L39, L40, L46, L48, L59, L61, L62, L66, L70 all say "owed"), so bl20's pending card runs are not a reason
to drop it. REPORT-c136-changelog-draft.md's exclusion sections (:39-60) do not mention bl20 at all - this is an
oversight, not a judgement call. Fix: add the line (the branch's own text is the source; group: Fixes or Speed by
user impact - the report's grouping note :73-76 already contemplates exactly this class) or document the exclusion.

### LOW-1 - port-idx-fp16-rope-lazy: the exclusion's stated reason is contradicted by the tree

REPORT-c136-changelog-draft.md:59-60 excludes the branch because "`SAGUARO_IDX_FP16` is already in 1.3.5; the
residual `SAGUARO_ROPE_TABLE_LAZY` could not be verified as new - excluded rather than risk a duplicate line."
The first half is right (`SAGUARO_IDX_FP16` is in release/1.3.5's prefill.cpp and tools/test_repeatable_switches.py).
The second half is not: `SAGUARO_ROPE_TABLE_LAZY` appears in ZERO files of release/1.3.5 (tree-wide grep), while
the branch introduces it (engines/qfn/include/strata/core/layer.hpp, src/core/layer.cpp,
src/kernels/cuda/native_rope.cu, the generate.cpp/prefill wiring, and the `test_repeatable_switches.py`
classification). It is new, it is a user-facing opt-in switch (`=1`, default off; per the branch's
REPORT-port-idx-fp16-rope-lazy.md:21-24 it leaves the session's RoPE table out when nothing will read it, its
readers refuse a null table with a said line, and it is bit-neutral when on), and the branch's review passed
(tip af69a6328, MERGE-WITH-NITS). The exclusion is disclosed and flagged for the manager (:59-60 "Flagged here
for the manager"), which is why this is LOW and not MEDIUM - but the manager should know the stated reason does
not hold: the choice is between a new-switch line and a documented exclusion, not between a line and a duplicate.

### INFO-1 - the report's exclusion list is a summary, not a full accounting

Three passed-review branches whose omission is reasonable but undocumented: `dm1-qwen4-dmtp` (passed, tip
8689ed3f3 MERGE-WITH-NITS; its only content is the README's DMTP row cec5c58ba for a feature already shipped
before 1.3.5 - release/1.3.5 CHANGELOG.md:92 carries the DMTP drafter line; the coder's own scan caught it -
passed_now.tsv - but final_set.tsv and the report's exclusions drop it silently); the four ref/ROADMAP doc
branches `n2-qwen38-27b`, `n2b-qwen38-27b-refs`, `n3b-gemma4-refs`, `n4-polystrata-models` (planning/reference
docs, no user-facing line - the report names the sibling `n3-gemma4` skip but not these); and
`int134b-repeatable-env` (code shipped - 33e11cb66 is an ancestor of release/1.3.5; only the REPORT/REVIEW
commits are branch-unique). None needs a draft line; the report's completeness claims ("the final set was 112
branches", :29-31) would be airtight with a one-line "and the doc-only/ref-only branches need no line" note.

### INFO-2 - "arch14-* (7 design docs)" is 8

REPORT-c136-changelog-draft.md:50 says seven; the list and final_set carry eight arch14 branches (INT-136-LIST
#58-63 and #105-106: platform-dup, cpu-simd, legacy-names, kernel-libs, summary, ondisk-formats, d-cpu-dispatch,
d-platform). The exclusion stands (design docs, no user-facing line); the count is off by one.

### INFO-3 - "the shipped changelog uses both" (PR numbers and repo credits) is half-right

REPORT-c136-changelog-draft.md:12-13 keeps upstream PR numbers and repo credits on the ground that "the shipped
changelog uses both". True for PR numbers (170 hits in release/1.3.5's CHANGELOG.md) and for basalt/Strata, but
"PolyStrata" appears ZERO times in the shipped changelog while the draft names it 10 times (L41, L46, L48, L90...).
PolyStrata is an upstream credit, not task/host/agent jargon, so the plan's ban is not engaged - but the report's
claim overstates the precedent, and a reader of the draft will meet a repo name the released notes never used.

### INFO-4 - draft L46's parenthetical mislabels the switch

`docs/CHANGELOG-1.3.6-DRAFT.md:46` - "the prompt's expert staging streams in tiles (`SAGUARO_STREAM_STAGE`, off by
default) (PolyStrata's staged-tile gains, ported)". `SAGUARO_STREAM_STAGE` is the SSE2 streaming-store staging-copy
port (x13's REPORT-x13-qfn-poly-gains.md:25 - `STRATA_POLY_STREAM_STAGE` -> `src/poly/stage_copy.hpp`, upload-only
destinations, plain memcpy when off); the "staged-tile gains" are `SAGUARO_Q36_STAGED_TILES`, which the draft
correctly places in the flagged block (L90). "streams in tiles" and the parenthetical conflate the two; suggest
"the prompt's expert staging copies use streaming stores (`SAGUARO_STREAM_STAGE`, off by default) (PolyStrata's
SSE2 staging-copy port, x13)". Also worth the manager noting at merge time (not a draft defect): L46's source
branch x13 is based on pre-removal c13dfb561, so its general-engine hunks (expert_source/prefill/stage_copy) will
meet 1.3.5's evolved files - the draft flags the family dependency for the q36 half (L83-85) but not for this half.

### INFO-5 - style notes (no action owed)

The draft's `#### Fixes` / `#### Speed` / `#### Platform` / `#### Tools` sub-headings do not occur in any shipped
section (release/1.3.5's CHANGELOG.md has zero `####` lines) - the grouping is the plan's ask and the heading form
is a reasonable expression of it in a file marked "- DRAFT"; the `### Saguaro 1.3.6 (unreleased)` header itself
matches the form ple-locked-double-count's branch already uses. The meta-note (L3-11) names the missing source
file, the substitute list and the report - appropriate for a draft, and it must come out (with the "- DRAFT"
suffix) at publication, which the header already signals.

## Verdict rationale

The deliverable is a draft for the manager's curation, explicitly marked as such, and its substance survived every
check: ~30 lines traced to branches, every spot-checked number, switch name, default and upstream PR number
matching the branch's own text, the grouping and the no-jargon rules held, the q36 dependency flagged exactly
where it belongs, and the hard exclusions (shipped-in-1.3.5) all verified against the release tree. MEDIUM-1 is
one missing line whose source text already exists on the branch, and LOW-1 is disclosed and flagged - both are
publish-time fixes the manager makes while curating, which is what MERGE-WITH-NITS covers here. Had the bl20 gap
been accompanied by other missing entries, the verdict would have been FIX-FIRST; it is not.

Reviewer run: read-only in-worktree; relative paths only; no cd/cd .., no git stash, no pkill/pgrep -f; no
sub-agents; no GPU of any kind (no CUDA/HIP binary, no engine, no nvidia-smi - nothing was built); no test module
run (the plan names none; docs-only); scratch/ only for temp files (the copied list and the per-branch sweep
outputs); `serve/qfn_engine.py` untouched; nothing else edited or committed - this file (force-added past the
shared info/exclude that names REVIEW-RESULT.md at its line 42, `git check-ignore -v --no-index` confirmed, the
house way) is the one write, committed named-path, no attribution lines.