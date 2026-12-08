# FIX-REPORT-up-poly-1207 — fixes for REVIEW-RESULT.md (verdict FIX-FIRST) against REPORT-up-poly-1207.md

Task: fix every FIX-FIRST finding and the cheap nits from `REVIEW-RESULT.md`, commit each fix, then
report. The plan (`PLAN-up-poly-1207.md`) is **report-only** and names no test module, so this is a
Markdown-only change to `REPORT-up-poly-1207.md` (the sole changed file, one commit per finding,
named-path adds, no attribution lines). No builds, no GPU runs, no CUDA/HIP test binaries, no engine,
no `nvidia-smi`. Nothing outside the worktree was read or written; temp/output files stayed under
`scratch/` (gitignored).

**Outcome:** all six FIX-FIRST findings (H1, H2, M1, M2, M3, M4) and all five nits (N1-N5) are fixed.
The top-10 ranking is unchanged (the review: "the top-10 ranking itself survives every correction").
The §3.1 commit-table hash set now equals the 76-commit window exactly (both directions empty, no
duplicates). Seven fix commits sit on top of the review commit `8dbf7b10d`; the reviewed report commit
`24c790e68` and the review commit are untouched.

Fix commits (oldest first):

| Finding | Commit |
| --- | --- |
| H1 | `4e18ea0e7` |
| H2 | `3abc46588` |
| M1 | `9600c2fd5` |
| M2 | `bfb44c95b` |
| M3 | `6975f47be` |
| M4 | `a838bf601` |
| N1-N5 | `e197463d2` |

## Finding -> what changed

### H1 — `26971b106` (NVFP4 four-row AVX2) misclassified NA on a false premise. FIXED.
The row said "we ship no NVFP4 weights". False, and re-verified here: `docs/INKLING2.md:27` ships
Inkling-2 experts as NVFP4 (layers 0-39) + MXFP8 (40-47); the tree carries NVFP4 CPU decode kernels
(`src/ik2/ik2_cpu.hpp:3` "NVFP4 experts only ...", `:41-42 nvfp4_rows`, `src/ik2/ik2_lane.cpp:585-586`
`nvfp4_512`/`nvfp4_256`). **Changed:** class NA -> **AH**, with a compare note (their 4-row/AVX-VNNI
shape vs our `nvfp4_256`/`nvfp4_512`). The AH classification is the one the review asked for.

### H2 — `3137bc98b` (reasoning_effort xhigh, Qwen3.8) rationale false and self-contradicting. FIXED.
The row cited `serve/frontend.py:85` "our Flash-Next template is no_think/low/high/max" — but
`frontend.py:84-85` (and `:231,299`) is the **Hy4-flash** template comment. Taken literally the clause
would mean Flash-Next lacks xhigh, making the commit a PORT candidate, not NA. **Changed:** the clause
now says Flash-Next runs Qwen's own template whose levels are xhigh/high/low/off
(`tools/qwen4/chat_template.jinja:99-100`, `docs/MODELS.md:452-453`), xhigh its default
(`tools/maya_quants.py:48-50`; upstream's own `3137bc98b` body "xhigh is that template's own default
level"); the correct second half (`serve/qwen4_encoding.py:127` xhigh) is kept; and the Hy4-flash
anchor is called out so the mistake is not repeated. The **NA verdict stands** (we already have xhigh).
Note: `docs/MODELS.md:452-453` sits in the Qwen4 section and says "high (its default)" there, so the
"xhigh its default" claim is attributed to `maya_quants.py:48-50` + the upstream body (both name
Flash-Next/qfn explicitly), not to MODELS.md — MODELS.md is cited only for the level list.

### M1 — "we are the origin" of the direct PLE reader (x2) is false. FIXED.
Both rows (`0794bc505` at REPORT:257 and PR `473` at REPORT:315) claimed we originated the direct PLE
reader. **Changed:** the origin claim is removed from both; AH/I classifications stand (we have the
pieces, anchors verified). Verified provenance on this HEAD: `engines/qfn/src/ngram/ple_reader.cpp`
(555 lines) and `engines/qfn/src/kernels/ngram.cpp` (696 lines; `:37 g_ple_prefetch`, `:345
PleIo::Direct`) were **added by the Strata import `4f780fe71`** (2026-11-18; absent in its parent, so
present at import) — i.e. from Strata, the common ancestor both trees credit (`NOTICE.md:3-4,7`), not
from us. Upstream's Direct reader predates the import: their oldest `-S PleReader` commit `01529aaa8`
(2026-09-24, 35 PleReader mentions in its diff), and `0794bc505`'s body calls it "the Direct reader the
Flash Next engine uses for its own PLE" / "The reader is PR #440's (closed)".
**Deviation from the review's detail (same conclusion):** the review's M1 said ple_reader.cpp was
"added 2026-12-06 in `2f623acc5`" and "hardened in `e1fbec213` as a port from Basalt". On this tree
`2f623acc5` only **modified** ple_reader.cpp (+12 lines, bl31 step 2); `4f780fe71` added it. And
`e1fbec213` (the Basalt port) is **not an ancestor of this branch** — it lives on
`saguaro/q1-bs1p4-ple-reader` / `saguaro/int-135` — and the current ple_reader.cpp carries no Basalt
attribution. The fix is therefore grounded in the verified Strata-import provenance + upstream
precedence rather than the Basalt port; the finding's conclusion ("we are the origin" is false) is
unaffected and in fact stronger (the reader entered with the import, exactly as the review says of
`g_ple_prefetch`).

### M2 — P6's evidence row mislabels its numbers and inverts the VRAM economics. FIXED.
**Changed (REPORT:130-131):**
- "+22% RU, +7% JA **MTP acceptance**" -> "+22% RU, +7% JA **decode tok/s**" with the raw numbers
  (Russian 84.78 vs 69.29, Japanese 81.83 vs 76.25, from `ef3f90eab`'s body) and an explicit "decode
  throughput, not MTP acceptance" note.
- "VRAM **152 MiB** (copy) ... **saved**" -> the 152 MiB 2-bit-head copy is a **cost**
  (`ef3f90eab`: "the copy costs 152 MiB of VRAM, which English text gets nothing for"), not a saving —
  this was inverted inside the item whose stated motivation is VRAM headroom.
- "**116.8 MiB** (Q4 head) saved" -> 116.8 MiB is the packed Q4_0 draft-row **size** (`9fb8d0ce0`:
  106K rows vs 170.3 MiB Q6_K / 220.6 MiB Q8_0); the saving versus those alternatives is
  **53.5 / 103.8 MiB** (170.3-116.8 / 220.6-116.8), restated as such.
- The DFlash2 round **−17-19% GPU time** figure is kept (the review confirms it is correct).
**Consistency follow-up:** the adjacent "Why" line (REPORT:132) repeated "multilingual MTP acceptance";
changed to "multilingual decode throughput" so it no longer contradicts the corrected evidence.

### M3 — commit count wrong (75 vs 76); two window commits unclassified. FIXED (counts in the report; the commit-message count deliberately left — see below).
The window holds **76** commits: `scratch/simplexai-labs_PolyStrata.commits.txt` has 76 lines (its last
line has no trailing newline, which is what made `wc -l` report 75) and its hash set equals
`git -C scratch/polystrata log --since=2026-12-02 --pretty=%h` exactly. **Changed:**
- Count corrected 75 -> 76 at REPORT:15 (section 0) and REPORT:196 (§3.1 heading).
- Added the two missing table rows: `7ad625e40` (RX 6700 XT poly.11 rdna2 bench — **I**/evidence; it was
  mentioned only in passing at the §2 cheap-intake line) and `5c04b6554` (TUI CI hipBLASLt expectation
  + Windows timing/isolation flakes — **NA**, their TUI/CI). The §3.1 table now carries **76 rows**; the
  hash set equals the window set in both directions with no duplicates (re-verified after the edit).
**Why the third location is not changed:** the review lists commit `24c790e68`'s message ("Classify all
75 commits") as the third spot. Fixing a message would require rewriting that already-reviewed commit
and replaying the review commit `8dbf7b10d` on top of it, which would invalidate `REVIEW-RESULT.md`'s
own citation of `24c790e68` (and the run constraints discourage history rewriting). The corrected count
now lives in the durable record — the report itself (the intake record later tasks cite) and this
FIX-REPORT — so the false "75" no longer appears in any live document.

### M4 — license section's credit premise is false on the tree under review. FIXED.
REPORT:41-42 said "`NOTICE.md` already credits PolyStrata for the X13 ports, so the credit channel
exists". On dev/HEAD `NOTICE.md` has **zero** mentions of PolyStrata/simplexai (re-verified:
`grep -c -i 'polystrata\|simplexai' NOTICE.md` = 0). **Changed (§1):** reworded to "dev's `NOTICE.md`
does **not** yet credit PolyStrata (0 matches) - the credit lives on the **unmerged** X13 branch
(`saguaro/q1-x13-qfn-poly-gains` `NOTICE.md:12-15`, as §4 notes); a port should add it the house way
(NOTICE.md entry + the file header, as X13 did)." The X13 credit paragraph is verified at
`NOTICE.md:12-15` on that branch.
**Consistency follow-up:** the same false claim is repeated in §7's bottom line ("NOTICE credit already
established for PolyStrata in `NOTICE.md`"); reworded to point at the unmerged X13 branch's credit and
the house way, so the record is internally consistent.

### N1 — the "76-87 tok/s decode" range for `4b1adf73f` is selective. FIXED (all three spots).
76-87 matches only the MTP arm at >=32K (76.2-86.9); the controlled sweep spans 54.3-86.9 incl. the
no-draft 8K arm (54.3) and mtp_8k (62.4) (`scratch/polystrata/docs/bench-results/2026-12-04-community-
rx-9070-xt-qwen4-35b-a3b-ud-iq4-xs/README.md:70-81`). **Changed:** qualified to "MTP decode 76-87 tok/s
at 32K-505K (sweep 54.3-86.9)" in section 0 (REPORT:36), the P3 evidence line (REPORT:98), and the
`4b1adf73f` table row (REPORT:260) — the review cited two spots; the third (the table row) carried the
same selective range, so it is qualified too. The prompt range 578-2409, 8/8 NIAH and 13.7-14.3 GB are
unchanged (they verify).

### N2 — `c721c9836` anchor points at a comment, not the kernel. FIXED.
`iq_avx2.cpp:13` is the gathered-decode header comment; the multi-token `row_dot` is
`engines/qfn/src/kernels/cpu/iq_avx2_rows.inl:82` (included at `iq_avx2.cpp:374,380`). **Changed:**
anchor re-pointed to `iq_avx2_rows.inl:82` with the include lines; the AH substance is unchanged.

### N3 — `b0dfd3792` anchor overstates `frontend.py:1523`. FIXED.
`:984` verifies (tag scanning inside parameter values); `:1523` is `_stream`'s streaming **value**
`raw_decode` (partial-value handling, `frontend.py:1521-1526`), not tag scanning. **Changed:** anchor
split — "`serve/frontend.py:984` tag scanning inside parameter values, `:1521-1526` partial-value
`raw_decode` in `_stream`". The AH+I class stands.

### N4 — "house precedent n4/X13 measured GDN MMA at KL 0.00014" mislabels the measurement. FIXED (both spots).
The KL 0.00014 / top-token 1/20 numbers are **PolyStrata's own**, as recorded in
`ROADMAP-polystrata.md:227-230` (branch `saguaro/q1-n4-polystrata-models`) from upstream's data; X13
explicitly did not measure gdn_mma (report `e90cb2478`: "gdn_mma ... compared, not duplicated").
**Changed (§2 P4, REPORT:111-112):** reworded to attribute the figures to PolyStrata via the n4 roadmap
and note X13 compared without measuring. **Consistency follow-up:** §5's P4 test line (REPORT:374) said
"KL gate (house precedent 0.00014)"; changed to "(their 0.00014, recorded in the n4 roadmap)" so the
test list no longer implies we measured it.

### N5 — P8's anchor omits where `SAGUARO_PIPED_MTP` is read. FIXED (both spots).
`generate.cpp:837,3372` covers `--batch-mtp` / `SAGUARO_BATCH_MTP`; `SAGUARO_PIPED_MTP` is read at
`engines/qfn/src/program/generate.cpp:6271,6275` (the review's "add the lines or drop the third name").
**Changed:** added the PIPED lines in §2 P8 (REPORT:159-161) and in the PR `570` row (REPORT:289), which
carried the same anchor. The third name is kept, now correctly anchored.

## Not changed (and why)

- **The "75" in commit `24c790e68`'s message** (M3's third location): left as-is. Correcting a commit
  message means rewriting that reviewed commit and replaying the review commit on top, which would
  invalidate `REVIEW-RESULT.md`'s citation of `24c790e68`; the run constraints discourage history
  rewriting. The corrected count lives in the report and here instead. (See M3 above.)
- **The top-10 ranking and every other classification:** untouched. The review states the ranking
  survives every correction; no finding required re-ordering or re-classing a top-10 item. The only
  classification change is H1 (`26971b106` NA -> AH, a commit-table row, not a top-10 item) and the two
  new M3 rows (`7ad625e40` I, `5c04b6554` NA).

## Tests / GPU

- **Tests run: none.** The plan (`PLAN-up-poly-1207.md`) is report-only and names no test module; these
  fixes are Markdown edits to the survey report and change no code, so no test module is named or owed.
  Per the run constraints nothing that uses a GPU was run (no CUDA/HIP test binaries, no engine, no
  `nvidia-smi`), and no build was performed. Only read-only `git`/`grep`/`sed` over the worktree and
  `scratch/` were used to verify the anchors above.
- **GPU tests owed to the manager by these fixes: none.** The fixes change only the report's text.
- The report's §5 already lists the manager-side card verification each **future top-10 port** would owe
  (P1-P10: T4/P40/RX 9070 XT bit-parity, KL/NIAH gates, racecheck, etc.). That list is unaffected by
  these corrections and is reproduced here only so the manager has it in one place: it is unchanged
  because no finding touched a top-10 item's substance or ranking.

## House-style notes

- One commit per finding (H1, H2, M1, M2, M3, M4, then N1-N5 together), each a named-path
  `git add REPORT-up-poly-1207.md`; no `git add -A`. No Co-Authored-By / Claude-Session / Assisted-by
  lines. `scratch/` stays out of git (`.gitignore:22`; `git check-ignore` confirms the temp hash files
  are ignored). `FIX-REPORT.md` is named in the shared exclude, so it is committed with `git add -f`
  (the house way, as the review notes for the report and REVIEW-RESULT.md).
- Stayed inside the worktree the whole run (relative paths only; the upstream clone is the in-worktree
  `scratch/polystrata`). No `cd`, no `git stash`, no sub-agents, no paths outside the worktree.