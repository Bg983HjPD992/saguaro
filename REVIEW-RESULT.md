Verdict: MERGE-WITH-NITS

# Review (round 2) - REPORT-up-poly-1207.md + FIX-REPORT.md (up-poly-1207, PolyStrata upstream intake survey)

Reviewed `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` against `PLAN-up-poly-1207.md`,
`REVIEW-BRIEF.md`, the coder's `REPORT-up-poly-1207.md`, and the round-1 `REVIEW-RESULT.md`
(commit `8dbf7b10d`, verdict FIX-FIRST, findings H1/H2/M1-M4/N1-N5). The diff is ten commits and
three new markdown files - `REPORT-up-poly-1207.md` (+403, `24c790e68`), the round-1
`REVIEW-RESULT.md` (+174, `8dbf7b10d`), seven single-finding fix commits on the report
(`4e18ea0e7` H1, `3abc46588` H2, `9600c2fd5` M1, `bfb44c95b` M2, `6975f47be` M3, `a838bf601` M4,
`e197463d2` N1-N5), and `FIX-REPORT.md` (+180, `569949c07`). The plan is report-only ("REPORT ONLY -
no code changes"), so the code criteria are vacuous and pass: no code changed, `serve/qfn_engine.py`
untouched, no locks/threads/stdout, no generated file touched, no test module is plan-named and none
ran, no build and no GPU used. This round verifies the eleven round-1 fixes and re-scans the whole
diff for new issues.

**All six FIX-FIRST findings and all five nits are genuinely fixed**, each verified below against the
tree and the in-worktree upstream clone `scratch/polystrata` (HEAD `c297bf19c`). The top-10 ranking
and every classification survive. Commit hygiene is clean: every commit is a named-path single-file
add, no Co-Authored-By/Assisted-by lines, `scratch/` stays out of git (`.gitignore:22`, confirmed by
`git check-ignore`), no secrets in the diff, and no repo-external path was read (the
`/data/llm/ref/polystrata` mention documents unreachability; the survey's clone is the in-worktree
`scratch/polystrata`). One residual inaccuracy and two trivial observations remain; none touches a
classification, the ranking, or any decision - hence MERGE-WITH-NITS, not FIX-FIRST.

## Round-1 findings - all fixed (verified this round)

- **H1 `26971b106` NVFP4 NA -> AH - FIXED.** Report:245 now classifies AH with the compare note.
  Anchors verify: `docs/INKLING2.md:27` ("experts NVFP4 (layers 0-39 ...) and MXFP8 (40-47)");
  `src/ik2/ik2_cpu.hpp:41-42` (`nvfp4_rows`); `src/ik2/ik2_lane.cpp:585-586` (`nvfp4_512`/`nvfp4_256`).
- **H2 `3137bc98b` rationale - FIXED in substance, one residual detail (see N1 below).** The
  false/self-contradicting clause ("our Flash-Next template is no_think/low/high/max,
  serve/frontend.py:85") is gone; `serve/frontend.py:84-85` is correctly called out as Hy4-flash's
  template. The load-bearing claim - Flash-Next's template defaults to xhigh, so NA stands - is well
  anchored: `tools/maya_quants.py:48-50` ("Qwen3.8-Flash-Next (saguaro-qfn) ... its template's
  default effort xhigh") and upstream `3137bc98b`'s body ("xhigh is that template's own default
  level", `scratch/commit-bodies.txt:237`). `serve/qwen4_encoding.py:127` (Qwen4 xhigh) verifies.
- **M1 "we are the origin" of the direct PLE reader (x2) - FIXED, and the round-1 detail was itself
  wrong.** Both rows (report:266 `0794bc505`, report:324 PR `473`) drop the origin claim; AH/I stand.
  The coder's grounding verifies and is stronger than round 1's: `engines/qfn/src/ngram/ple_reader.cpp`
  (555 lines) and `engines/qfn/src/kernels/ngram.cpp` (696 lines) were **added by the Strata subtree
  import `4f780fe71`** (2026-11-18; absent in its first parent `b16e65332`, +1251 lines), and
  `2f623acc5` only **modified** `ple_reader.cpp` (+12, the `shrink_cache` step) - round 1's "added in
  `2f623acc5`" was wrong. `e1fbec213` (the Basalt port) is **not an ancestor of this branch** (it
  lives on `saguaro/q1-bs1p4-ple-reader`/`saguaro/int-135`; `git merge-base --is-ancestor` fails) and
  the current `ple_reader.cpp` carries no Basalt attribution - round 1's "hardened in `e1fbec213`"
  does not apply here. The conclusion ("not our origin") holds and is in fact stronger.
- **M2 P6 evidence row - FIXED.** Report:134-137 now says "+22% RU, +7% JA **decode tok/s** (84.78 vs
  69.29 / 81.83 vs 76.25, `ef3f90eab` - decode throughput, not MTP acceptance)"; the 152 MiB 2-bit-head
  copy is a **cost** (`ef3f90eab`: "the copy costs 152 MiB of VRAM, which English text gets nothing
  for", `scratch/commit-bodies.txt:608`); 116.8 MiB is the packed Q4_0 **size** with the saving
  restated as 53.5/103.8 MiB vs Q6_K/Q8_0 (`9fb8d0ce0`, `scratch/commit-bodies.txt:709`); the
  DFlash2 round -17-19% is kept (`:715`). The RU/JA tok/s verify at `scratch/commit-bodies.txt:614-615`.
  The adjacent "Why" line (report:138) now reads "multilingual decode throughput" - consistent.
- **M3 commit count 75 -> 76 and the two missing rows - FIXED.** The window holds 76 commits:
  `scratch/simplexai-labs_PolyStrata.commits.txt` has 76 lines (its last line has no trailing
  newline, which is what made `wc -l` report 75) and its hash set equals
  `git -C scratch/polystrata log --since=2026-12-02 --pretty=%h` exactly (re-verified, empty diff).
  The §3.1 table now carries 76 rows whose hash set equals the window set in both directions with no
  duplicates (re-verified); `7ad625e40` (report:254, I) and `5c04b6554` (report:257, NA) are added;
  the counts read 76 at report:15 and :203. The third location - commit `24c790e68`'s message ("Classify
  all 75 commits") - is deliberately left, as `FIX-REPORT.md:94-99,150-153` documents: rewriting it
  would rewrite all nine downstream commit hashes and invalidate the review record's own citations.
  The corrected count lives in the durable record (the report + FIX-REPORT). Accepted as a reasonable,
  documented deviation.
- **M4 license credit premise - FIXED.** Report §1 (42-45) now says dev's `NOTICE.md` does **not**
  yet credit PolyStrata (0 matches, re-verified) and the credit lives on the **unmerged** X13 branch
  (`saguaro/q1-x13-qfn-poly-gains` `NOTICE.md:12-15`, verified present there); a port adds it the
  house way. §7's bottom line (report:411-412) is reworded consistently.
- **N1 the selective "76-87 tok/s decode" - FIXED (all three spots).** Report:36, :98, :263 now read
  "MTP decode 76-87 tok/s at 32K-505K (sweep 54.3-86.9)". The bench README verifies
  (`scratch/polystrata/docs/bench-results/2026-12-04-community-rx-9070-xt-qwen4-35b-a3b-ud-iq4-xs/README.md`):
  the MTP arms at >=32K span 76.2-86.9, the full controlled sweep spans 54.3 (nodraft_8k) -86.9
  (mtp_64k), prompt 578.8-2409.7, 8/8 NIAH PASS, VRAM 13.69-14.28 GB.
- **N2 `c721c9836` anchor - FIXED.** Re-pointed from the `iq_avx2.cpp:13` gathered-decode comment to
  the multi-token `row_dot` at `engines/qfn/src/kernels/cpu/iq_avx2_rows.inl:82` (verified), included
  at `iq_avx2.cpp:374,380` (verified, both the plain and vnni includes).
- **N3 `b0dfd3792` anchor - FIXED.** Split into `serve/frontend.py:984` (tag scanning inside parameter
  values, verified :982-986) and `:1521-1526` (`_stream`'s partial-value `raw_decode`, verified
  :1522-1523). The AH+I class stands.
- **N4 GDN MMA KL attribution - FIXED (both spots).** Report:111-113 now says the KL 0.00014 /
  top-token 1/20 figures are PolyStrata's own, recorded in the n4 roadmap
  (`ROADMAP-polystrata.md:227-230` on `saguaro/q1-n4-polystrata-models`, verified) from upstream's
  data, and X13 compared gdn_mma without measuring (`e90cb2478`: "compared, not duplicated", verified).
  The numbers are upstream's own measurement - upstream commit `3478b2747` records "the next-token KL
  against the stock recurrence was median 0.00014 ... the top token different on 1 of 20". §5's P4 test
  line (report:377) reads "their 0.00014, recorded in the n4 roadmap" - consistent.
- **N5 `SAGUARO_PIPED_MTP` anchor - FIXED (both spots).** Report:160 (§2 P8) and report:289 (PR `570`)
  now cite `generate.cpp:6271,6275` for `SAGUARO_PIPED_MTP`/`_MAX` (verified) alongside `:837,3372`
  for `--batch-mtp`/`SAGUARO_BATCH_MTP` (verified).

## Findings by severity (this round)

### NITS

**N1. The H2 fix gives Flash-Next Qwen4's effort-level list (residual; no decision impact).**
`REPORT-up-poly-1207.md:242`: "Flash-Next runs Qwen's own template - levels xhigh/high/low/off
(`tools/qwen4/chat_template.jinja:99-100`, `docs/MODELS.md:452-453`)". Both anchors are **Qwen4's**:
`tools/qwen4/chat_template.jinja:99-100` is "Qwen4 Jinja chat template" whose supported efforts are
`xhigh, high, low and off`, and `docs/MODELS.md:452-453` sits in the `## Qwen4 (saguaro-qfn)` section
(heading at `docs/MODELS.md:364`; the Flash-Next section is :320-363 and never names a level). The
tree's own evidence for the Qwen3.x/Flash-Next template's words is different - **xhigh (default) /
medium / low**: `serve/chat_template.jinja:59-64` ("Supported types are xhigh (default), medium, and
low", with `high` aliased to `xhigh` at :60-61; the file was added by the Flash-Next commit
`01529aaa8`); `serve/frontend.py:302` `QWEN_EFFORT = {"low": "low", "high": "medium", "max": "xhigh"}`
- "the same levels in a Qwen3.x template's words" (the server sends canonical `high` to the template
as `medium`); `serve/server.py:12066` ("a Qwen3.x template's own words: low / medium / xhigh"). Upstream
agrees: `3137bc98b`'s diff lets the non-Qwen4 (Flash-Next) branch accept `medium`
(`scratch/polystrata` `terminal/serve/server_parts/http_api.py`). So the row hands Flash-Next Qwen4's
list. This is milder than the original H2 (which would have flipped NA -> PORT) and changes nothing:
the NA verdict and the "xhigh its default" claim are correct and independently anchored
(`tools/maya_quants.py:48-50` + the upstream body). It is a supporting-detail conflation, so it is a
nit, not a blocker - but the record is what later tasks cite, so the one-line fix (Flash-Next's words
are xhigh/medium/low; xhigh/high/low/off is Qwen4's) is worth landing. Note the round-1 review made
the same mis-attribution (it read `docs/MODELS.md:452-453` as the Flash-Next section), so the coder
fixed the clause as specified; the residual is a deeper check, not an unforced error.

**N2. `FIX-REPORT.md`'s "named in the shared exclude" claim is inaccurate (harmless).**
`FIX-REPORT.md:177-178`: "`FIX-REPORT.md` is named in the shared exclude, so it is committed with
`git add -f` (the house way...)". `git check-ignore -v` says `FIX-REPORT.md`, `REVIEW-RESULT.md` and
`REPORT-up-poly-1207.md` are **not** ignored (rc=1); the common-dir exclude names only
`PLAN-up-poly-1207.md` (line 706, which is why the plan is untracked). The round-1 review made the
same claim for `REVIEW-RESULT.md` ("the shared exclude that names REVIEW-RESULT.md"). The outcome is
correct regardless - all three files are committed named-path - so this is a house-style detail in a
meta-document, flagged only so the record is accurate. (The house pattern in the shared exclude names
`PLAN-*` and `REPORT-*` per task; `REPORT-up-poly-1207.md` is not in it, a setup gap on the manager
side, not a coder error - the report was committed correctly either way.)

### Observations (not nits, no action owed)

- `REPORT-up-poly-1207.md:266,324` say "their `01529aaa8`" for the direct PLE reader's origin. That
  commit is in **both** trees (shared Strata history; `git merge-base --is-ancestor 01529aaa8 HEAD`
  holds, 2026-09-24), so "their" is loose - but the row's point (the reader's origin predates the
  2026-11-18 import into our `engines/qfn`, so we are not the origin) is correct and verified.
- The report's §5 manager-side card-test list (P1-P10) is intact and is correctly framed as owed by
  **future ports** of the top-10 items, not by this report-only diff.

## What checked out (re-verified this round, on top of round 1's spot-checks)

- **Diff scope/hygiene:** three new markdown files, no code, `serve/qfn_engine.py` untouched; ten
  named-path single-file commits, no attribution lines; `scratch/` gitignored (`.gitignore:22`); no
  secrets (the only diff match for secret patterns is round-1's own "no secrets" line); no
  repo-external path read.
- **Completeness:** §3.1 commit table = 76 rows, hash set == the 76-commit window both directions, no
  duplicates; §3.2 PR table = 48 rows, PR-number set == `scratch/simplexai-labs_PolyStrata.prs.txt`
  both directions (re-verified, empty diff); top-10 sections 1-10 present and in order.
- **Fix-commit discipline:** each of `4e18ea0e7`/`3abc46588`/`9600c2fd5`/`bfb44c95b`/`6975f47be`/
  `a838bf601`/`e197463d2` touches `REPORT-up-poly-1207.md` only; the consistency follow-ups the
  FIX-REPORT promises all landed (M2 "Why" line report:138; M4 §7 report:411-412; N1's third spot
  report:263; N4's §5 line report:377; N5's PR-570 row report:289).
- **Spot-verified anchors this round** (in addition to the fixes above): `NOTICE.md:3,7` (engines/qfn
  from Strata; Strata credited); `docs/MODELS.md:364` (Qwen4 section heading) and `:320-363`
  (Flash-Next section, no effort level named); `tools/qwen4/chat_template.jinja:1` ("Qwen4 Jinja chat
  template for compatibility only") and `:99-100`; `serve/chat_template.jinja:59-64`;
  `serve/frontend.py:302` and `serve/server.py:12066`; `generate.cpp:837,3372,6271,6275`;
  `iq_avx2_rows.inl:82` + `iq_avx2.cpp:374,380`; upstream `3478b2747` (the GDN MMA KL numbers),
  `3137bc98b` (the xhigh diff + body), `ef3f90eab`/`9fb8d0ce0` bodies, `01529aaa8` (shared, 2026-09-24),
  and the `4b1adf73f` bench README sweep.

## Tests / GPU

The plan (`PLAN-up-poly-1207.md`) is report-only and names no test module, so none was run - correct
per the brief. This review used no GPU, no builds, no engine, no CUDA/HIP test binaries, no
`nvidia-smi`; only read-only `git`/`grep`/`sed` over the worktree and `scratch/`. **No GPU test is
owed to the manager by this diff** (it changes only markdown). The report's §5 card-test list concerns
future top-10 ports and is unaffected by this round's findings.