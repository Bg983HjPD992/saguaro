# REVIEW-RESULT - up-sweep-1213b

**Verdict: MERGE-WITH-NITS.**

Range reviewed: `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` = one commit
(`71f05ad696`) adding exactly one file, `REPORT-up-sweep-1213b.md` (+659). Docs-only: no code,
no build file, no generated file, no test changed. The plan (PLAN-up-sweep-1213b.md) is
"read + rank only, no code" and names no test module, so the change is the report itself; the
review therefore checked the report's verifiable claims against the tree at HEAD, its process
compliance, and the brief's checklist below.

## Brief checklist

- **Correctness bugs**: no code to be wrong. Every our-tree file:line citation in the report was
  spot-checked and resolves at HEAD: serve/frontend.py:1668 (`class OutputParser`), :1690
  (`quoted_think_end`, #1407), :2066, :2236 (end-of-generation flush), :978/:1138/:1367/:1628/
  :2044 (the five `self.buf +=` sites), :973/:1135/:1226/:1228/:1531/:1576/:1986 (per-value
  `json.dumps`), :2010 (`_hold`), :2057/:2129/:1937 (hold tuples), :646/:670 (deepcopy);
  serve/server.py:4276 (`call_marks`), :8985 (`openai_collect`), :9014-9015, :9108
  (`anthropic_collect`), :9121/:9123/:9125, :8841/:8995 (`saguaro_late_close`), :8300/:8320
  (hold-back trim), :10140+ (`/health`), :11241/:11255 (`failed_seen`); serve/responses.py:346
  (deepcopy), :408, :431; engines/qfn/src/program/generate.cpp:1042 (`prompt_cache_root = 2048`),
  :2538 (`checkpoint_restore`), :2632 (join wait), :851-855 (`expert_profile_save_min = 10.0`),
  :26818-26839 (root scan + #458 tail exclusion), :4306-4310 (Qwen3.6 refusal);
  engines/qfn/src/core/arch_defaults.cpp:14-23 (SAGUARO_GFX12_DEFAULTS, "Reported exact ... on an
  R9700") and :117 (`SAGUARO_HIP_WMMA`, "1"); qsa_prompt_attn.cu:2484+ (gfx12 default-on,
  KL 0.0003/0.0014 note); expert_cache.hpp:173 ("it never evicts"), expert_cache.cpp:145/:174;
  verify.cpp:5053/:5120 (`commit_deferred`); peer_experts.hpp:42-46 (complement-only `open`);
  dflash2.cpp:504-512 + dflash2.cu:840-844; native_bf16.cu:269-340 and native_mmvq.cu exist.
  The zero-hit greps all reproduce: `grid_pad`, `FITQ`, `commit_settle`/`pipe_land`,
  `grammar_spec`/`_grammar` (serve), `gr_up_mix` - zero hits in the named trees; no HTTP
  cache-clear endpoint (the only `cache_clear` hits are functools in serve/test_telemetry.py).
  The golden-fixture claim holds: serve/chat_golden.json entry 1 (0-based) carries "You are a
  helpful assistant" inside a header entry, entry 7 carries the tools section. DsmlRewriter's
  `buf.find("<")` fast path exists (serve/frontend.py:~1000); OutputParser._feed has none -
  as §2.2 states.
- **Feature OFF unchanged**: trivially - no code, no switch, no build surface touched.
- **Locks/threads/stdout**: N/A (no code).
- **Generated file**: serve/qfn_engine.py untouched (`git diff` over the range is empty for it);
  the source+generator rule is moot.
- **Tests**: the plan names no test module ("read + rank only, no code"); report §6 correctly
  states none run, none owed. The manager's GPU list is in the report (§6 item 1: the #2492
  GRID_PAD A/B on mortar after any port) - unchanged by this review; no CPU test was owed and
  none was run beyond read-only greps.
- **Skip-list deviation (report §0)**: the plan's skip paths are outside the worktree; the report
  recovered the four prior reports from git history into scratch/prev-*.md instead. Verified:
  the four named commits exist (26d04839cd, 5ae4534d9d, 7d97c54a98, 0d2cbe255f) and the
  recovered files match the claimed line counts exactly (176/554/100/629). The deviation is
  disclosed in §0 and again in open question 5. Compliant with the run rules, correctly handled.
- **Data consistency**: the working data under scratch/up-sweep-1213b/ backs the counts -
  prs.tsv files 45+80+4+2 = 131 PRs (§0's "131"); prev_pr_numbers.txt 391 distinct numbers;
  basalt_commits_window.tsv 12 rows (the "12 in-window"); strata_commits.tsv empty (Strata main
  unmoved in the window); diffs/ holds the six cited commit diffs (50cdafebe4, 84264884a5,
  b69cc9c940, b726928d61, d481d3c6eb, f5c7cd1a58).
- **Paths outside the repo / secrets**: none read or written (git metadata of this repo only);
  no secret-like strings in the report (scan clean; "ksanislo, authenticated" is an account
  name, no token).
- **Commit discipline**: one commit, one named file, force-added past the shared info/exclude
  (verified: the file is named at line 1231 of the shared exclude, exactly as §7 claims); no
  Co-Authored-By / Claude-Session / Assisted-by trailers; PLAN-up-sweep-1213b.md left untracked
  as stated; scratch/ gitignored at .gitignore:22 as claimed.

## Findings by severity

### NIT-1 - the base is described as "1.3.7-rc1"; the local tags say otherwise (REPORT-up-sweep-1213b.md:10)

§0 calls the base `cde67168cb` "1.3.7-rc1 + slot-picture-saves". Locally, tag `v1.3.7`
(`60d7fdb7b8`, labeled q1-rel-137-final) is an ancestor of `cde67168cb` (merge-base check), and
no `1.3.7-rc1` tag exists in this repo (`git describe`: v1.3.6-185-gcde67168cb). The rc1 label
fits the remote q1-rel-137 rc-line narrative (§8 Q7, remote at rc7) but not the local tag
state. No finding changes as a result - the report's own §0 note says the known line drift is
the only difference and every claim holds on the rc line - but the base should name the tag
state it was verified against.

### NIT-2 - bare `arch_defaults.cpp` citations without the directory (REPORT-up-sweep-1213b.md:205, :396)

The file is `engines/qfn/src/core/arch_defaults.cpp`; §2.1 and §2.6 cite it as bare
`arch_defaults.cpp:14-23` while the rest of the report uses full paths. Content verified at the
cited lines (see checklist); style only.

### INFO-1 - two claimed opened diffs are not in the retained scratch evidence (REPORT-up-sweep-1213b.md:596)

§6 lists "#2492/#2255/#2541/#2542/#2123/#2612 diffs and comments" as read, and §2.1 (:199)
names #2492's patch files, but scratch/up-sweep-1213b/diffs/ retains only the six basalt commit
diffs - no artifact for #2492 (Strata open PR) or #2612 (basalt open PR), and none for any PR
body/comment. Every our-tree claim in those sections is independently verified above, so nothing
here is wrong; the upstream-side details (#2492's numbers, #2612's 401-repro) rest on the
report's text alone and cannot be re-checked from the worktree. Noted for the record only.

## The manager's card list

Stands as the report wrote it (§6): item 1, the #2492 GRID_PAD A/B on mortar (HIP build, chat +
agent decode with/without MTP on the Qwen4 UD-Q4_K_XL config, greedy byte-identity on/off) after
any port; item 2, nothing else in this window owes a card. This review adds nothing to it and ran
no GPU work of any kind.

## Process

Review read-only against the tree; the only file written and committed is this REVIEW-RESULT.md
(force-added past the shared info/exclude that names it at line 42, the house way - cf.
cde67168cb); nothing else edited or committed; no test module run (the plan names none); no GPU
touched (no CUDA/HIP binary, no engine, no nvidia-smi); no paths outside the worktree read,
listed or written; no sub-agents; no questions asked; relative paths only; no `cd`, no
`git stash`, no `pkill -f`/`pgrep -f`, no `git add -A`; no scratch files needed.