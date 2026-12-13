# REVIEW-RESULT-ideas-ledger-1213 - MERGE-WITH-NITS

Reviewed `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` (one commit, `c84bb34a41`, one file:
`REPORT-ideas-ledger-1213.md`, +411, no deletions) against `PLAN-ideas-ledger-1213.md` and
`REPORT-ideas-ledger-1213.md`, per `REVIEW-BRIEF.md`. The diff is a survey report only: no code, no
build file, no generated file, no test touched. Every checklist item below holds; the findings are
report-pointer drift and one source-list omission - nothing blocking, nothing owing a code change.

## Checklist (the brief's items)

1. **Correctness bugs** - none possible in a markdown-only diff. Internal accuracy: ~40 of the
   report's file:line references and 40 cited commit hashes were opened or `git cat-file`'d; the
   substance of every claim checked holds (verified list below). The drifted pointers are LOW-1..3.
2. **Feature OFF unchanged (byte-identical paths)** - trivially satisfied: the diff adds one file and
   touches no code path; `git diff --name-status` over the range shows only `REPORT-ideas-ledger-1213.md`.
3. **Locks / threads / stdout interleaving** - N/A: no code in the diff.
4. **Generated file** - `serve/qfn_engine.py` untouched (not in the range's name-status); the
   source+generator rule is not engaged.
5. **Tests** - the plan is survey-only and names no test module ("Survey only, no code, no GPU, no
   sub-agents"); the report discloses "Tests run: None" with the same reason (REPORT-ideas-ledger-1213.md:374-379).
   Nothing was owed and nothing ran; this review ran no test either (none named), and no GPU command
   of any kind (no build, no engine, no nvidia-smi).
6. **No paths outside the repo, no secrets** - the diff writes only inside the repo. The report's
   external paths (`/data/llm/docs/PERF-LEDGER.md`, the live FUTURE-IMPROVEMENTS.md, CARD-BATCHES.md,
   WORK-QUEUE) appear only as disclosed plan inputs, each declared outside/absent and reconstructed
   in-tree; the reconstruction claims verify: `docs/FEATURES.md:12` ("docs/PERF-LEDGER.md does not
   exist in this tree"), `INT-136-LIST.md:7-14` (CARD-BATCHES absent, same finding), and
   `scratch/FUTURE-IMPROVEMENTS.md` is byte-identical to `git show 96f400192e:FUTURE-IMPROVEMENTS.md`.
   Secret-pattern greps over the report are clean. Commit message carries no Co-Authored-By /
   Claude-Session / Assisted-by line (grep exit 1). House way verified through git only:
   `git check-ignore --no-index` shows `REPORT-*.md` excluded at `info/exclude:1139` (force-add was
   required and used), the PLAN excluded at `:1138` and left uncommitted, `scratch/` excluded at
   `.gitignore:22` and untracked; working tree clean.
7. **GPU discipline** - nothing built or run; the report carries its own "GPU / card work left to the
   manager" section (REPORT-ideas-ledger-1213.md:381-389) covering the three branch-merge A/Bs, the
   DFlash2 lists, resume-first's card test + syntax checks, NT512, BasinKV, the CKPT_LIVE_REUSE
   write-volume run, one-copy's HIP parity, the §1 audits' repros, and int-137a §8's carried list.
   Complete against the plan's asks; this review adds nothing to it.

## Findings by severity

**LOW-1 - six file:line pointers in the report have drifted; every referenced symbol exists and the
claims verify at the corrected locations.** The report's own method note ("ALREADY-HAVE carries our
file:line, opened at this HEAD", REPORT-ideas-ledger-1213.md:47-48) makes pointer accuracy part of
the deliverable, so a follow-up survey pass should fix these; no classification changes:
- REPORT:298 - `serve/qfn_engine.py:2871-2904` for `_held_prefix`/`_held_of`/`_edited_prefix`: the
  definitions are at `serve/qfn_engine.py:2930`/`:2939`/`:2951` (call sites `:2512`, `:2993`,
  `:3008-3009`); `:2871-2904` is the slot queue loop. ~60 lines off.
- REPORT:297 - `mmvq_multi_parity (engines/qfn/CMakeLists.txt:1320-1325)`: actually
  `engines/qfn/CMakeLists.txt:1355-1357`. ~33 lines off.
- REPORT:74 - "the engine flags exist (`generate.cpp:1075-1076` / `:975`)": the `spec_min_p`
  declaration is at `engines/qfn/src/program/generate.cpp:977` (comment `:975-976`) and the
  `mtp_q4` comment/declaration at `:1077`/`:1078-1079`. 1-3 lines off; the claimed defaults
  (0.0 / "" off, upstream's 0.5 not imported) verify at those lines.
- REPORT:339 - "`generate.cpp:8454-8475`'s `s2` recompute": the recompute is at
  `engines/qfn/src/program/generate.cpp:8510-8511` (`s2 = fit.slots; min with profile.size()`);
  `:8454-8475` is the Mac `kMetalAutoCacheSlots` cap. ~55 lines off; the profile-only-cap claim holds.
- REPORT:287,304 - "`dflash2.cpp:504-512`'s one `df2_kv_ring` call per layer, `dflash2.cu:840-844`'s
  grid carries the rows": the call is at `engines/qfn/src/core/dflash2.cpp:532` (exactly one call
  site - the claim holds) and the launch at `engines/qfn/src/kernels/cuda/dflash2.cu:894-896`
  (`dim3(rows, heads)` - the grid-carries-rows claim holds). ~30-50 lines off.
- REPORT:60,75,309 - "`--spec-min-p` 0.7->0.5 (`CHANGELOG.md:306`)": the entry is at
  `CHANGELOG.md:305` (`:306` is the SLOT_TAKEOVER line). One line off.

**LOW-2 - REPORT:346 cites "basalt `e417b8c5`, the 1212 gap" (Ampere peer expert tier) but §0's
source list does not include its source.** `e417b8c5` is an upstream Basalt commit, not in this repo
(`git cat-file -e` fails; the only in-tree trace is the message of `45ae3c0bda`, the up-basalt-1212
survey, which §0 does not list - it lists only `REPORT-up-basalt-1207.md` / `22861ebdc`). Traceable,
but a reader following §0 cannot find it; add up-basalt-1212 (`45ae3c0bda`) to the consulted list or
mark the citation as external.

**LOW-3 - REPORT:408-409 overstates scratch/'s contents.** "What changed" says scratch/ holds
"FUTURE-IMPROVEMENTS.md + the eight recovered survey reports listed in §0"; scratch/ holds six of the
eight - `REPORT-resume-first-1212.md` and `REPORT-metal-slot-draft-null.md` are absent. Both are
readable from history at the cited commits (`ea6b12fe39`, `2cb29584b0` - both verified), so nothing
was lost, and scratch/ is gitignored/untracked either way: no merge impact, the description is just
inaccurate.

## Verified spot list (coverage behind the verdict)

Opened and accurate at this HEAD: `native_mmvq.cu:2404-2415` (`native_q8_0_one_copy` false under
`__HIPCC__` - §0.5's claim), `:2980-2988` (SM75_Q8G), `expert_cache.cpp:526` (elastic K/V give-back
comment), `expert_cache.hpp:91-95` (`cap_auto_cache_slots`), `arch_defaults.cpp:23-46` (gfx12 table,
`SAGUARO_Q8_PACKED=1`, the owed 9070 XT A/B comment), `q8_one_copy_parity.cpp:63` (SKIP on HIP) +
`engines/qfn/CMakeLists.txt:1378-1382` (SKIP_RETURN_CODE 77), `DIVERGENCE.md:634-635` (slots 8->4),
`CHANGELOG.md:75-104` (#2373/#2334/#2312/#2280 fixed), `:105` (resume-first), `:106-111` (one decode
path), `:112` (auto cap), `:308` (CKPT_LIVE_REUSE), `fused_gr.cu:223/235/257` (`a.mixed`, S26 QFUSE),
`FEATURES.md:12`, `INT-136-LIST.md:7-14`/`:391-393`, `METAL.md:191`, `window.cpp:2709` (`mtp_draft`),
`mtp.cpp:712-717` (MTP_HEAD2) + `capture_round`/`capture_step` at `:1597`/`:1650`,
`session_log.cpp:653-691`, `session_dir.cpp:140-142` (env parse, off by default),
`ds4_store.hpp:170-178` (`cls_[]` size classes), `prefill.cpp:4708-4716` (IDX_FP16 area),
`loop_guard.py:338` (MEMO env), `peer_experts.hpp:42-45` (complement-only `open`),
`host_limits.hpp:19` (`kWinHipAutoChunkCap = 6144`), `ling_main.cu:924-935` (top-k one pass),
`ds4_model.cu:1281-1287` (DS4_LAYER_YIELD), `frontend.py:843` (logprobs), `response_schema.py:1`,
`engines/qfn/CMakeLists.txt:24-29` (SYCL mutually exclusive), root `CMakeLists.txt:910-913`
(port-maya-1166 lookup comment). 39 of 40 cited commit hashes exist (the exception is LOW-2's
external `e417b8c5`). Every cited in-tree path exists: `q8_one_copy_rule.hpp`,
`draft_vocab_qwen4.bin`, `tools/draft_vocab.py`, `engines/qfn/src/basinkv/`, `suffix_copy.hpp`,
`tools/qfn/kl.py`, `tools/card_tests/burst_edit_ab.py`, `docs/design/burst-edit.md`,
`DESIGN-qwen4-dflash2.md`.

## Verdict

MERGE-WITH-NITS. The range is the survey report the plan asked for, its structure matches the plan
(§0 top 5 / §1 FOR-1.3.7-FINAL / §2 ranked / §3 classified + the done list), its deviations are
disclosed in-run, and its claims verify. The three LOWs are pointer drift and one source-list
omission in a document whose value is its pointers - fix them in the next survey pass or leave them;
nothing blocks the merge. REVIEW-RESULT.md is the only file written and committed (named-path,
force-added past the shared `info/exclude:42` that names it, the house way); no code edited, nothing
else committed, no GPU touched, no test run (the plan names none).