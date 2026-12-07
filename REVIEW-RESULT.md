# REVIEW-RESULT-up-basalt-1207

MERGE-WITH-NITS

Reviewed `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` (2 commits: 4335a9de9, daa7f05ac) against
PLAN-up-basalt-1207.md and REPORT-up-basalt-1207.md. The diff is one new file, REPORT-up-basalt-1207.md (561 lines),
and nothing else - exactly the plan's "REPORT ONLY - no code changes" scope. No correctness bugs, no blockers; one
trivial citation nit and two observations below. Everything substantive in the report was independently re-verified
and holds.

## What was checked, and how

### Plan conformance

- Top-10 PORT candidates, ranked by expected value with evidence (their commit/PR + measured numbers) - present
  (REPORT-up-basalt-1207.md:107-276); full classified table A-R with AH/NA/PORT/IDEA per row and a why for each
  (REPORT-up-basalt-1207.md:296-470); license position per source (REPORT-up-basalt-1207.md:81-105). All four plan
  deliverable requirements met.
- "Commit only the REPORT (force-add past the exclude, the house way)": both commits touch only
  REPORT-up-basalt-1207.md (`git log --name-status` over the range: one A, one M, same path). The file is tracked
  at HEAD.
- "Named-path commits, no attribution lines": 0 hits for Co-Authored-By / Claude-Session / Assisted-by in either
  commit message; author Ken Sanislo <ken@intherack.com> on both.
- "No builds, no GPU runs": nothing was built (no artifacts, no cmake dirs); serve/qfn_engine.py is byte-identical
  to the base (sha256 e4b6bd5c... equal at ec20e9978 and in the worktree), so the report's claim "serve/qfn_engine.py
  untouched (nothing built, nothing owed to the extractor)" is true and the generated file needs no regeneration.
- The plan's input files were indeed never copied in: plans/ does not exist in this worktree and `git log --all --
  'plans/*' '*jesdga95*'` returns nothing - the report's regeneration disclosure (REPORT-up-basalt-1207.md:22-31)
  matches the tree. The replacement inputs are in-worktree: scratch/basalt (clone), verified as disclosed - main
  07bf510c, 5552 commits, tip date 2026-12-07.

### Coverage claims (re-run independently)

- All 425 commit hashes of scratch/jesdga95_basalt.commits.txt appear in the report; all 146 PR numbers of
  scratch/jesdga95_basalt.prs.txt appear (bare-number match - several rows cite PRs without the "PR" prefix, e.g.
  "115/389", "232/249/248", "1219*/1161*").
- Every hex string in the report (452 candidates) resolves to a commit in the basalt clone or in this repo, with
  one exception: bd1f5191, the ExLlamaV3 commit disclosed as third-party at REPORT-up-basalt-1207.md:89-90 -
  expected, not in either clone.
- Arithmetic claims exact: 26 commits with author dates before 12-05 (REPORT-up-basalt-1207.md:301-302); date
  range 12-02..12-08; 104 in-window + 42 pre-window PRs (REPORT-up-basalt-1207.md:474-478); the date column is the
  author date while --since filters by commit date (spot-check 96712599: author 12-04, commit 12-06).
- Every markdown table block has consistent cell counts (programmatic check over all 19 tables).

### Citation spot-checks (~60 file:line claims across both trees)

All accurate unless listed under NIT-1:

- ple_reader.cpp: worker_loop at :299-327 holding mu across pump() with the submit at :311; collect's cv_done wait
  with no spin at :496-508; error-path ticket erases at :505/:518 in HEAD and :560/:574 on the bs1p4 branch
  (verified with `git show saguaro/q1-bs1p4-ple-reader:...`).
- memory: engines/qfn/src/platform/memory.cpp:185-197 one mlock that names the limit and never raises it,
  memlock_limit_text at :168-177; src/platform/memory.cpp:64 the plain "mlock failed (raise ulimit -l)" note.
- generate.cpp: :1049-1062 the --ple-io direct default / ram mlock ("VirtualLock on Windows, mlock elsewhere") /
  --kv fp16|int8 with the G-C gate / q4_0 / k8v4; :741-743 the sixteen-separate-page-faults note; :24112/:27316
  SAGUARO_SPEC_COUPLED.
- expert_cache.hpp:155-158 the never-evicts quote verbatim; expert_cache.cpp:664 ("full: no eviction,
  deliberately") and :669-676 (device_slot bounds against the allocated count); expert_source.cpp:6768-6772 the
  POSIX_FADV_DONTNEED measurement (~200 major faults/s, +8 ms a window, ROCclr pin-in-place locks).
- server.py: :4118-4121 the Qwen4 CALL_MARK-by-token-id reading; :7709-7713 the quoted-marker rule; :940
  "rejected, never truncated".
- The expf/__expf split, every site: precise expf at gdn.cu:36, gr.cu:67, native_gdn_preprocess.cu:51,
  native_gr_postops.cu:36, ple.cu:126, native_qsa.cu:100, glm_batch.cu:330; __expf at cvec.cu:43, fused_gr.cu:58,
  fused_gdn.cu:44, s2_expert_grouped.cu:182; and the per-file counts exact: dflash2.cu 5, dmtp.cu 4,
  qsa_decode_attn.cu 8, qsa_pattn.cu 5, iq_kernels.cu 7, native_mmvq.cu 1, native_moe.cu 1.
- sampler.cu:179 (min(1, p/q) + residual draw) and :487-506 (the residual-mass draw, the p==q-to-the-bit note);
  ds4_model.cu:566/:1618-1619/:1660-1665/:4871/:7008/:7248/:20408; ds4_os.hpp:221 (pread_par).
- iq_avx512.cpp:6-8 (BIT-IDENTICAL to ggml's AVX2 dot), :11-13 (format list), :221-226 (the maddubs/madd fold),
  :404-410 (iq512_supported gate); native_expert.cpp:39/:113-121 (VNNI+VBMI gate)/:157/:196 (nt>=2 exact rows)/
  :266 (ggml-cpu fallback for nt<2); src/ds4/ds4_iq_cpu.cpp:271/:667 (the type-number mapping); exl3_cpu.cpp:1-9
  (MIT, turboderp).
- models.py:7/:23 (kv_streaming/kv_resident), :101 (reserve_mib in GLM_KEYS), :1076 (ernie_key); layer.cpp:627/
  :654/:735 (cudaHostRegister vs cudaHostAlloc(Mapped)), :1157 (refused grow), :1854 (read-piece refusal);
  draft_policy.cpp:13 (kShape) and draft_policy.hpp:25 (kMaxT=8 in HEAD, as the base disclosure says); verify.cpp:
  :3295/:3352/:3408 (helper-thread launch paths); saguaro.py:654-656 (ernie55 pack); docs/SETTINGS.md:846 and
  docs/MODELS.md:126/:384; iq_kernels.cu's vec_dot_q5_0_q8_1 present at HEAD pre-port (the -16 offset only on the
  unmerged bs1p1 branch, consistent with A5).
- Harness files cited as existing do exist: engines/qfn/src/platform/memory_test.cpp, serve/lifeline.py,
  serve/test_qwen4_segments.py, serve/loop_guard.py, serve/response_schema.py, the tool-block tests
  (test_deepseek_tool_block.py et al.).

### Branch / base claims

- bs1p1 (0780f3a57, merge 94886a1df), bs1p4 (e1fbec213, merge 2a1bfff15), bs1p5 (6eeda7418, merge a977b5b92): all
  objects exist, none is an ancestor of HEAD - "Branch NOT yet merged into HEAD" correct for all three, and the
  cited merge hashes match the repo (a977b5b92 is the real merge).
- bs1-qwen4-tok's 6c326a12b IS in HEAD (the server.py:4118-4121 reading verified) - as claimed.
- MTP graft (722b2d8bf/d713cf6ee), kv-elastic (cc6df0a11), burst-a/b (14afa7096/dfd91b870): all exist, all NOT in
  HEAD - the base disclosure (REPORT-up-basalt-1207.md:37-45) is accurate; docs/design/burst-b.md exists in
  dfd91b870 and not in HEAD, as cited; HEAD's NOTICE.md carries no basalt credit (grep: 0 hits), as claimed.

### The brief's checklist

- Correctness bugs: N/A for code (none in the diff); the report's factual content verified as above.
- Behaviour with the feature OFF unchanged (byte-identical paths): N/A - no code, no feature; the diff cannot
  change any runtime path.
- Locks / threads / stdout interleaving: N/A - no code. (The report's own concurrency observations about basalt's
  cce2964d are descriptions of upstream, correctly scoped as a port task.)
- Generated file: serve/qfn_engine.py byte-identical to base (sha256 verified) - changed only via source +
  generator is vacuously satisfied; nothing was owed to tools/saguaro/extract_qfn_engine.py.
- Tests that really exercise the change: the plan names no test module ("REPORT ONLY - no code changes",
  PLAN-up-basalt-1207.md:6; "No builds, no GPU runs", :6), and the diff is documentation-only, so the report's
  "Tests run: none, and none owed" (REPORT-up-basalt-1207.md:494-497) is the correct position. Nothing to run.
- No paths outside the repo: the diff is one in-repo markdown file. The report discloses one `find /` listing slip
  (two out-of-worktree paths listed, neither opened; REPORT-up-basalt-1207.md:50-53 and :512-514) - honest,
  correctly scoped, and the type mapping was then taken from in-worktree sources (iq_avx512.cpp:11-13 and
  src/ds4/ds4_iq_cpu.cpp:271/:667, both verified above). The plan's /data/llm/ref/basalt was not used as a source
  (the in-worktree scratch/basalt clone replaced it, verified). The mentions of /data/llm/ref, /data/llm/maya, /tmp
  and /opt in the report are disclosure text, not accesses.
- No secrets: no token/key patterns in the report or either commit message (ghp_/gho_/github_pat_/sk-/AKIA/BEGIN/
  hf_ sweep: 0 hits). The report names the ksanislo account whose gh token worked (REPORT-up-basalt-1207.md:27) -
  an account name, not a credential value.
- Commit hygiene: daa7f05ac is the wording-only header alignment it claims (single-hunk diff, verified: the header
  now matches the Sources disclosure about the find / slip).

## Findings

### NIT-1 (trivial, citation) - REPORT-up-basalt-1207.md:123

Top-10 item 1 says "--ple-io direct reads the table from SSD and every decode window gathers PLE rows through this
reader (generate.cpp:1049-1053, the I/O thread default at :1055)". The range :1049-1053 is right (--ple-io help),
but engines/qfn/src/program/generate.cpp:1055 is `--ple-inflight N outstanding SSD reads (default 256)`; the
I/O-thread-default line is generate.cpp:1057 (`--ple-sync-submit ... (default: an I/O thread)`). Off by two lines;
the substance (the PLE gather runs on the default I/O thread) is correct. A port task following ":1055" reads the
wrong help line - worth the two-character fix whenever the report is next touched. Not merge-blocking.

### OBSERVATION-1 (scratch only, no action) - scratch/cited.txt

The ignored scratch file scratch/cited.txt (338 hashes, not referenced by the report) contains 8 hashes that appear
in neither the report nor the window file: 055267c2, 6aed742a, dcc17dd5 are unknown revisions in the basalt clone;
16ef38b2/1a2f6c92/6c605ad7/7c8064f1 are one-digit near-misses of hashes the report cites correctly
(16ef38b9/1a2f6c94/6c605ad4/7c8064f2); c0d20967 exists in the clone (2026-12-05, the PDL hc-read kernels) but sits
outside the 425-line window file. It reads as a half-finished artifact of the coder's own cross-check. The report's
coverage claims stand on their own (re-verified above); cited.txt should not be cited or acted on.

### OBSERVATION-2 (not verifiable from inside the worktree, no action) - the exclude claim

The report and 4335a9de9 say the report was "force-added past the shared REPORT-*.md exclude at info/exclude:703,
the house way". The shared exclude lives in the main gitdir (outside this worktree), so the line number cannot be
confirmed from here; `git check-ignore -v` (git's own ignore-status output, not a read of that path) shows
REPORT-up-basalt-1207.md currently matches no rule, while REVIEW-RESULT.md matches the shared exclude at line 42.
The report is committed and tracked either way, and this review's own file follows the same house practice (-f past
the exclude). No action.

## Tests run in this review

None owed: the plan names no test module and the diff is documentation-only (no code path exists to exercise).
What I ran, all read-only and inside the worktree: git log/diff/cat-file/merge-base/check-ignore over the range
and the cited branches; sha256sum of serve/qfn_engine.py against the base; python3 sweeps over
scratch/jesdga95_basalt.commits.txt / .prs.txt (hash and PR coverage, date arithmetic, table well-formedness,
secret patterns, hex-candidate resolution against scratch/basalt and this repo); sed/grep spot-checks of ~60
file:line citations in both trees; git -C scratch/basalt reads. No GPU, no engine, no nvidia-smi, no builds; no
path outside the worktree read, listed or written.

## GPU list for the manager

None. Nothing was built or changed, so there is no on-card verification this task owes - the report's own
"manager's GPU list: none for this task" (REPORT-up-basalt-1207.md:516-534) is correct. Its per-item gates for the
future port tasks (the bs1p4 selftest extension + --ple-io direct A/B, the memory_test modules under a lowered
RLIMIT_MEMLOCK, the bs1p1-style float64 parity + KL gate for any expf move, the R4.1 hit-rate measurement, the
G-C-style int8-KV acceptance gate, PR 1515's two-card split + picture + MTP repro) are consistent with the tree
(the cited harnesses exist) and are a sound hand-off for whoever picks the top-10 items up.