# REVIEW-RESULT - up-sweep-1214

**Verdict: FIX-FIRST** - the run's only deliverable, REPORT-up-sweep-1214.md, is truncated
mid-sentence and is missing plan items (2) and (3) plus the §4 tag comparison the report itself
cites; the code diff is empty (as the plan requires), so every code-side check is vacuously clean.
Complete the report from the surviving scratch/ data and commit it the house way before this run
counts.

## What was reviewed

`git diff 6741fa171e8302fd5785dbed3c5af00b95af38b4..HEAD` - **empty**: HEAD is the base commit
itself (`6741fa171e` "Saguaro 1.3.9"), the worktree is clean (`git status --porcelain` empty), and
the branch reflog carries only its creation from `saguaro/q1-rel-139` - nothing was ever committed
on `saguaro/q1-up-sweep-1214`. The plan is a read+rank-only survey ("no card time, no code
changes"), so the report is the deliverable; it exists only as the untracked, gitignored worktree
file (PLAN/REPORT/BRIEF/RESULT are all named in the shared info/exclude - lines 1248/1249/41/42).

## Findings

### HIGH-1 - the report is truncated; plan items (2) and (3) and §4 are missing (REPORT-up-sweep-1214.md:325)

The file ends mid-sentence at line 325: `- **Card test owed**: mortar (gfx1201) CLI A/B first -`
(no trailing newline; `wc -l` 324). Against the plan's three output items:

- **(1) crash/wrong-output/hang items - PRESENT** (§1, 15 items, each with our file:line and an
  APPLIES/DOES-NOT-APPLY-class label; structure conforms).
- **(2) "the top 5 speed items with short briefs (what, their numbers and hardware, our file:line,
  the switch, the card test owed)" - 1 of 5 present, and that one incomplete.** §2.1 (Strata #8809,
  REPORT:302-325) breaks off inside "Card test owed"; §2.2-§2.5 do not exist.
- **(3) "the rest, one line each, ranked by gain vs cost" - MISSING.** No §3, though the report's
  own last line cites it (REPORT:324, "basalt #2261 is the layer-split sibling, §3").
- **The plan's release-tag comparison ("compare the TAG CODE, not only titles") - MISSING.** No §4,
  though the report cites it twice (REPORT:7 "Release tags compared by code, not titles (§4)";
  REPORT:52 "= the v0.2.31 tag - app-layer only, §4").
- The headline's "six items closed with anchors this run" (REPORT:19) cannot be checked: §1 shows
  three ALREADY-HAVE closures (REPORT:130 Strata #9240, REPORT:146 Basalt #2373, REPORT:161 Basalt
  #2305); the other three were presumably in the missing text - unverifiable as it stands.
- **No fuller copy exists anywhere**: `git log --all -- REPORT-up-sweep-1214.md` is empty, and the
  branch reflog shows no commit. The truncation looks like a run killed mid-write, not an editorial
  choice.
- **The fix is cheap**: the window's working data survived under `scratch/up-sweep-1214/` (verified
  below - the five PR lists, the new-number diff, the main-commit JSONs, the v0.2.31 file list,
  `bodies/`, and the six recovered prior reports). Completing §2.2-§2.5, §3 and §4 from that data
  and committing the report (force-added past the exclude, the house way - cf. 71f05ad696, which
  committed REPORT-up-sweep-1213b.md exactly so, "PLAN and scratch/ left uncommitted") closes this
  finding.

Everything the report DOES contain is high quality: §1's items are each anchored to our tree with
file:line and a verdict class, the disclosed skip-list recovery is sound (INFO-1), and the
spot-checked anchors are accurate (the list below). The truncation is the only blocking defect.

### NIT-1 - drafting.py anchor off by one (REPORT:15, REPORT:318)

REPORT:15 and REPORT:318 cite `engines/qfn/strata_control/drafting.py:147` for
`ENGINE_SERVES_DFLASH2 = False` with "the flip note at `:141-146`". Actual: the assignment is at
engines/qfn/strata_control/drafting.py:146 and the flip-note comment block at :141-145 (:147 is
blank). The claim itself is exact - the constant is False, the comment says "Flip this when the
engine serves it".

### NIT-2 - may_be_string anchors off by one (REPORT:167-168)

REPORT:167-168 cite `serve/frontend.py:1267-1290` with "an anyOf / oneOf with such an alternative"
at `:1277-1280` and allOf-at-every-part at `:1282-1284`. Actual: `may_be_string` is defined at
serve/frontend.py:1268-1290, the anyOf/oneOf loop at :1278-1280, allOf at :1281-1283. The substance
(union branches are read; §1.5's ALREADY-HAVE verdict on Basalt #2305) holds - see also
serve/frontend.py:903-911, where `declared_type`'s docstring confirms the report's "stops at the
top-level type - the safe direction" claim verbatim in substance.

### NIT-3 - the "#2299-class hold-back" anchor points at the wrong region (REPORT:90)

REPORT:90 cites `serve/frontend.py:1958-1975` for the hold-back. That region is
`_flush_held_markup`/`_release_raw` - the flush/release side (the PolyStrata PR 598 dead-markup
hold). The hold-back decisions are at serve/frontend.py:2269 (`_hold`), :2313-2349 (the
written-marker hold-back) and :2421 (the call_start hold). The substantive claim still stands on
verified anchors: the `OutputParser.finish()` docstring at serve/frontend.py:2563-2564 ("an
unterminated tool call is returned as content"), the server's call at every end including the cap
(serve/server.py:8618), `finish` opening at `"length"` (serve/server.py:7932), and the engine's end
winning only when it differs (serve/server.py:8444-8451). §1.1's CHECK verdict (Basalt #2628 class
applies to our tree by reading) is sound; only the cited region is off.

### NIT-4 - two §0 bookkeeping counts (REPORT:62-63)

"the four main-commit JSONs" - scratch/up-sweep-1214/ holds three (basalt_main.json, poly_main.json,
strata_main.json; no maya_main.json, consistent with Maya main unmoved per REPORT:53-54, but the
count is wrong). "bodies/ (the 56 PR bodies read)" - the directory holds 62 files (20 basalt, 10
maya, 13 poly, 19 strata; 56 may be the read subset, but the report's own wording ties the count
to the directory).

### INFO-1 - the skip-list recovery is sound and fully verified

The plan's skip files live in sibling worktrees the run rules forbid reading; the report discloses
(REPORT:35-45) that it recovered them from this repo's git history instead - the house way. Verified:
all six source commits resolve (71f05ad696, 0a22a7d0aa, 26d04839cd, 5ae4534d9d, 7d97c54a98,
0d2cbe255f); the recovered `scratch/up-sweep-1214/prev-*.md` match their commit versions
byte-for-byte (prev-up-sweep-1213b.md diffed IDENTICAL against `71f05ad696:REPORT-up-sweep-1213b.md`)
and the line counts match the report's claims exactly (658/334/176/554/100/629); `scratch/` is
gitignored (.gitignore:22) and uncommitted, as the report states. The 1213b report's own commit
message (71f05ad696) confirms the same recovery method was used last run - precedent, not
deviation.

## The brief's checklist, item by item

- **Correctness bugs**: none in the diff (empty). In the report: HIGH-1 above; the spot-checked
  anchor set below found only the NIT-1..3 inaccuracies.
- **Behaviour with the feature OFF unchanged (byte-identical paths)**: vacuously true - zero code
  changes; HEAD == base; worktree clean.
- **Locks (no nested acquire of a non-reentrant lock), threads, stdout line interleaving**: N/A -
  no code, no threads, no output changes.
- **Generated file (serve/qfn_engine.py) changed only via source + generator**: not owed - the file
  is untouched (absent from any diff; worktree clean). The report's two citations of it are
  accurate: the latin-1 decode at serve/qfn_engine.py:3803 and the `--draft-vocab cyrillic` hint at
  serve/qfn_engine.py:431 (both verified; §1.14's DOES-NOT-APPLY on Basalt #2217 stands).
- **Tests that really exercise the change**: N/A - there is no change to exercise. The plan names no
  test module ("Use gh api; no card time, no code changes"), so none were run and none are owed by
  this review. The report's §1.1 action correctly points the owed CHECK at the existing
  serve/test_*.py tool-call suites (CPU-only, ~1 agent-hour) - that test work belongs to the
  follow-up port, not to this survey.
- **No paths outside the repo, no secrets**: clean. The report names the sibling-worktree path
  (/data/llm/saguaro-q1-up-sweep-1213b/...) only to disclose that it was NOT read (INFO-1). The gh
  account name (ksanislo) appears for authenticated public reads - not a secret. A credential-pattern
  scan (ghp_/github_pat/AKIA/BEGIN/Bearer) over REPORT-up-sweep-1214.md and
  scratch/up-sweep-1214/ returned zero hits.
- **Verdict line first**: this file.

## Anchor verification (spot-checked ~30, all at this base)

Exact (file:line as cited, content as claimed): serve/frontend.py:2563-2564 (finish() docstring;
class OutputParser at :1858), serve/server.py:8618, :7932, :8444-8451, :9974, :11618 (the 401 JSON
refusals), engines/qfn/src/program/generate.cpp:7272 (the serve/batch/split refusal, message verbatim),
:7275-7281 (Strata #9240 comment + `df2.load(o.draft_model, primary_device, err)`), :7344 (DMTP's
literal-0 class note), :3815-3827 (the SAGUARO_DF2_QWEN4=1 opt-in), :29419 and :29791 (Qwen4
block-input taps / set_taps_mix), :3964-3982 (the RAM guard), :59 (conversation_copy.hpp's
narrow_sync include), :13436/:23371/:23930 (the session-folder background writer),
engines/qfn/src/core/session_dir.cpp:470-500 (the writer's job loop),
engines/qfn/src/core/expert_cache.cpp:386 (shrink), :403-409 (the residency retire, #2373),
:683/:689 (the LIVE bound guards), engines/qfn/CMakeLists.txt:633-634 (DFlash2 "exists in the CUDA
and HIP builds", verbatim), CHANGELOG.md:36-38 (the turn re-read fix),
engines/qfn/src/core/conversation_memory.cpp:82 (the mlocked-pages note - §1.6's "only lock
mention" claim holds), engines/qfn/src/platform/memory.cpp:49/:90 (the VirtualLock stop notes),
:166-168/:188-215 (the mlock path and its limit text), serve/response_schema.py:117-119 (the anyOf
read), engines/qfn/src/core/window_graph_test.cpp:2-4 (the launch-to-service no-flip rule),
engines/qfn/src/basinkv/basinkv.hpp:3-5 (ported from PolyStrata) and basinkv_opts.hpp:1-3
(SAGUARO_BASINKV*, default OFF - §1.11's "engine does not run BasinKV yet" carry-forward is
consistent), engines/qfn/src/core/layer.cpp:1518 (qsa_kv_elastic_shrink) and :2471-2473 (the
quiet-card/quiesced-shrink comment at :2471, the cited :2473 adjacent),
engines/qfn/include/strata/core/draft_cap.hpp:12-19 (cap 0 = --spec as given; the report's
`include/strata/core/draft_cap.hpp` prefix matches the file's own header comment at :1, though
every other engine citation in the report carries the engines/qfn/ prefix),
serve/qfn_engine.py:3803, :431. Off by one: NIT-1, NIT-2. Wrong region: NIT-3.

## GPU tests left to the manager

**None.** Nothing was changed or built by this run, so nothing needs a card. This review ran no GPU
work of any kind: no CUDA/HIP test binaries, no engine, no nvidia-smi - read-only git/file inspection
only. The report's own card-test debt (the §2.1 mortar gfx1201 CLI A/B, cut off mid-sentence)
belongs to the completed report's §2/§3 when it is written, not to this review; whatever card list
the finished report carries stands with the manager.

## Process note

REVIEW-RESULT.md is the only file written and committed - force-added past the shared info/exclude
that names it at line 42 (queried through `git check-ignore` only), the house way (cf. the prior
REVIEW-RESULT commits and 71f05ad696 for the sweep report); named-path commit of this file only; no
attribution lines; read-only otherwise - no code edited, no sub-agents, no questions asked, relative
paths only, no cd, no git stash, no git add -A; no test modules run (the plan names none); no GPU
touched; scratch/ untouched.