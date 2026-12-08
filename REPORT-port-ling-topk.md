# REPORT-port-ling-topk — Ling sampled top-k in one pass (upstream PR #1521), ported

The port's record: top-10 item 2 of REPORT-up-maya-1207 (#1521, "Ling sampler top-k in one pass", graded
PORT, Exact? yes, Effort XS-S, Risk low) onto saguaro/dev. One engine file, one hunk, no switch — the dist is
bit-identical, so it is ON unconditionally as upstream has it. No GPU runs anywhere in the task; the builds and
the on-card A/B are the manager's (the card script is scratch/port-ling-topk/run.sh).

## 1. What changed

- **Commit fe7a30174** (base ec20e9978, "Merge Saguaro 1.3.4 back into dev"): `src/ling/ling_main.cu`,
  +44/-23 — the upstream stat exactly. `build_target_dist` (the sampler's host-side candidate selection,
  ling_main.cu:895) now keeps the k best logits in a small heap in one pass when `top_k > 0 && top_k < V &&
  temperature > 0` (its front the worst kept, the same order — value desc then id asc — and the same 40/T cut
  afterwards), instead of listing every logit within 40/T of the best (at T = 1 nearly the whole vocabulary,
  ~3 ms a row on the CPU, and a verify window samples a row per token it checks) and selecting the k with
  `nth_element`. The no-top_k / T <= 0 / top_k >= V path is the old code verbatim in the else branch.
- **Source**: PR #1521's head commit `645a57368` ("maya-ling: the sampler's top-k in one pass (the same dist;
  sampled decode +18% on 3x RX 7900 XTX)", Derek Koch, 2026-12-02), fetched from the worktree's own `origin`
  (mw00/project-maya — the remote the plan names as the port source) into `refs/remotes/origin/pr/1521` and
  read from there. The PR is open, not merged; ported under the house procedure for unmerged PRs, cited
  "(upstream 645a57368, ported)" in the commit message.
- **Fidelity**: our `build_target_dist` was byte-identical to upstream's pre-change version (diffed, 84 lines
  both), so the hunk applied mechanically (`git apply`, no fuzz, no conflict); the ported function is
  byte-identical to upstream's post-change version (diffed, 105 lines both — scratch/port-ling-topk/
  func-new.inc vs upstream-func-post.txt). The only difference between our diff and upstream's is the hunk's
  offset line (our function sits at :895, upstream's at :758 — the file has diverged elsewhere: elastic KV,
  drafting fixes, as the report said).
- **The switch decision: none.** The numerics do not change, so the plan's rule puts this on the "ON only if
  bit-identical" side, and the bit-identity is proven (§2): ON unconditionally, as upstream has it. The house
  precedent is the ple-reader port ("none - no arithmetic touched, bit-identity proven with the repo's exact
  tests, ON unconditionally as upstream has it"). Upstream shipped no switch and no test with the commit.
- **License**: the main tree (`src/`) is MIT (REPORT-up-maya-1207 §2); the house credit for project-maya ports
  is NOTICE.md's blanket credit ("Project Maya (Peasant Smith and the Project Maya contributors) ... their MIT
  License and copyright notices are kept unchanged in LICENSE ... apply to this code") — the decode-graphs port
  of project-maya#1590 took the same position ("main tree MIT, NOTICE's blanket credit, the rename layer's
  check clean"), so NOTICE.md is unchanged. No CHANGELOG line at port time (the house's: at the merge — the
  layer-yield port's step 3 says so). No docs/SETTINGS.md row: the port adds no switch and no config key.
- **serve/qfn_engine.py / engines/qfn**: untouched (no QFN change; tools/saguaro/extract_qfn_engine.py owes
  nothing). **Version**: VERSION stays 1.3.5-dev — the plan's "Target 1.3.6" is recorded here; the house moves
  the version at release ("every published change moves the last number"), and no port task in this series
  bumps it (the layer-yield and decode-graphs ports left VERSION alone; the basalt-kv-int8 review confirmed
  "the version staying at 1.3.5-dev is right").

## 2. The bit-identity proof

Three legs, all CPU-only:

1. **By construction** (the set argument, checked line by line against both versions): with top_k set and
   T > 0, the old path takes the top k of S = {logit >= best - 40/T} (cut first, then select); the new path
   takes the top k of all V by the same total order (value desc, id asc — the heap's strict `>` replace keeps
   exactly that set: an equal value has a higher id, so it ranks below every kept one) and then drops what is
   below the same cut. The two sets are equal: when |S| >= k every member of S outranks every member outside
   it (values >= cut vs < cut), so top-k-of-V == top-k-of-S; when |S| < k the new path's extras are all
   < cut and the pop loop drops them (the loop can never empty the vector: cut < cands[0].second for T > 0,
   and elements equal to the cut are kept by both — old `>= cut`, new `< cut` pops). The else branch is the
   old code verbatim (best scan, T <= 0 early return, cut scan, empty check, nth_element+resize, sort);
   `inv_t` is the same float wherever it is used (the 0.0f arm is unreachable — T <= 0 returns earlier);
   `best_id = cands[0].first` equals the old argmax (the scan takes the first max, the sort puts the lowest
   id of equal maxes first). The exp/normalize/min_p/top_p tail is untouched.
2. **The harness** (scratch/port-ling-topk/identity.cpp — the ple-reader identity.cpp pattern): the pre-port
   function (func-old.inc, extracted byte-verbatim from git fe7a30174~1) and the post-port one (func-new.inc,
   == upstream's) run over one corpus and the returned distributions compared bit for bit (size, ids, and the
   probability doubles by memcmp). 345,096 cases, 0 mismatches, seed 20261207, exit 0:
   - an edge corpus over V in {1, 2, 3, 8, 64, 251, 1000} x 9 logit patterns (gaussian, ties, 30 copies of
     the max, all-equal, monotone, single spike, +-0.0, +-1e30/1e-30 extremes, values exactly on the 40/T
     cut) x T in {0, -1, 1e-20, 1e-7, 0.01, 0.6, 1.0, 1.3, 2.0, 10.0, 100} x top_k in {-3, 0, 1, 2, 5, 20,
     64, 100000} x top_p x min_p, each with and without penalties and with in-range / out-of-range / empty
     histories;
   - the penalty knobs' own edges (pen_n 0/-5/1/64/1e6, repeat within 1e-6 of 1, freq/present zero);
   - a 12,000-case randomized sweep in upstream's shape (T, top_k, top_p, min_p, penalties on random rows
     with and without ties) — upstream verified 10,800 such cases; ours is past it and at larger vocab sizes;
   - six rows at the real vocab size (V = 157184, the commit message's ~157K), sampled and penalized.
   The harness discriminates: the mutant (the heap's replace `>` flipped to `>=`, func-new-mutant.inc) fails
   it with 27,644 mismatches — the tie-breaking cases are exactly where it breaks.
3. **Upstream's own verification** (the commit message, quoted): "the same ids and probabilities in 10,800
   cases of T, top_k, top_p, min_p and penalties on random logits with and without ties. Without top_k, or at
   T = 0, nothing changes."

Disclosed edge, not bit-identical, no action: **NaN logits**. The old path collapses to {{best_id, 1.0}}
(every comparison with NaN is false, cands comes up empty); the new heap path keeps k NaN rows in an
implementation-defined order. The engine's logits are finite (GPU matmul outputs; the penalty block keeps
finiteness), a NaN row means the run is already broken, and upstream's verification is finite cases — but the
difference is recorded here rather than claimed away. Fixing it would mean deviating from upstream's letter
for a state that should not exist.

## 3. Tests run and their results (CPU-only, nice -n 19, one at a time, in-worktree)

The plan names no test module; "prove with the repo's exact tests" was read as the house port gates (the set
the decode-graphs port ran: "env names 8, settings doc 5, rename upstream 37, pre-75 and hip-compat clean")
plus the engine's own CPU test. All ran on g++ 14.2 / the venv python; no nvcc/hipcc/clang exists on this box
(re-verified: `which nvcc hipcc clang++` empty), so the CUDA/HIP builds are the manager's.

| Check | Result |
|---|---|
| identity harness (g++ -O2 -std=c++17 -Wall -Wextra, clean compile) | 345,096 cases, 0 mismatches, PASS |
| identity harness, mutant arm (`>` -> `>=`) | 27,644 mismatches, FAIL — the harness discriminates |
| ling_unit_test (g++ -O2 -std=c++20, the repo's model-free GPU-free ling tests, 21 tests) | ALL PASSED (re-run with TMPDIR in the worktree, the house way; the first run's own temp files went to /tmp via the test's temp_directory_path — the test's behavior, not a write by me; the recorded run is the TMPDIR one) |
| tools/check_pre75.py | rc=0 — 181 CUDA sources of the Pascal-tier engines (saguaro-ling included), every sm_70+ intrinsic guarded |
| tools/check_hip_compat.py | rc=0 — every CUDA name/header the HIP build compiles has a mapping (the ported code is pure std::, no CUDA names) |
| tools/test_rename_upstream.py (37 tests, incl. --check over the real tree) | OK — the rename layer is clean for this port (the hunk adds no upstream identifiers to rename) |
| tools/test_engine_env_names.py (8 tests) | OK |
| tools/test_settings_doc.py (5 tests) | OK |
| tools/test_repeatable_switches.py (5 tests) | OK — no new switch to classify (the port adds none) |
| scratch/port-ling-topk/run.sh: bash -n | clean |
| run.sh --dry-run | prints the plan for all three classes, runs and writes nothing, rc=0 |
| run.sh error paths | no args -> usage; class mac -> refused with the reason (Ling has no Metal path); unknown arg -> error; t4 without GGUF -> the clear error |
| run.sh's extraction functions | verified against the engine's real output shapes: the "T <id>" token lines, the "DONE ..." line, the "STAT tok_s=..." mid-run lines (excluded from the text compare), and the final stderr "ling stat: decode X ms/tok (Y t/s)" line (extract_ts -> Y) |

Not run here (and why): the CUDA sm_75 / sm_61 and HIP gfx1201 builds of saguaro-ling (no toolkit on this
box); tools/win_syntax_check.py over the file (needs a Linux configure's compile_commands.json — which needs
nvcc for the CUDA build — plus an xwin splat and clang 18+; Ling does build on Windows, SAGUARO_LING_WINDOWS=ON,
but the change is portable C++17 — the std:: heap family, no platform code, no #if _WIN32 — and both function
versions compile clean under g++ -Wall -Wextra; the qfn-windows task deferred the same gap to the manager's
xwin/clang/MSVC environment); the on-card A/B (the manager's, §5).

## 4. Files

- Committed: `src/ling/ling_main.cu` (fe7a30174, the only tracked change; named-path commit, no attribution
  lines). Steps 0, 2 and 3 changed no tracked file (the PR read, the verification artifacts and the card
  script all live under the gitignored scratch/), so they carry no commit — the house way (the ple-reader
  port's scratch evidence "stays uncommitted under scratch/").
- scratch/port-ling-topk/ (uncommitted): REPORT-up-maya-1207.md (the source report recovered from this repo's
  git history at 9a17e3fae — the reviewed final version; the plan's /data/llm/saguaro-q1-up-maya-1207/ copy is
  outside the worktree and was not opened), pr1521.diff (the upstream commit's diff), our.diff (the ported
  diff), upstream-ling_main-post.cu / upstream-func-post.txt / upstream-func-pre.txt / func-old.inc /
  func-new.inc / our-func.txt / our-func-post.txt (the byte-identity evidence), identity.cpp + identity
  (the harness and its binary), identity-mutant.cpp + identity-mutant + func-new-mutant.inc +
  mutant-stderr.txt (the discrimination check), ling_unit_test (the test binary), run.sh (the manager's card
  script), upstream-func-pre.txt. scratch/tmp/ held the TMPDIR re-run (the test cleans up after itself).
- The fetched ref refs/remotes/origin/pr/1521 (645a57368) stays in the repo's .git — harmless, and the
  disclosed source of the PR read (the sibling ports' gh-fetch disclosures are the same class).

## 5. The manager's card script and the GPU list (nothing was run here)

scratch/port-ling-topk/run.sh — usage: `GGUF=... IDS=... ./scratch/port-ling-topk/run.sh <class>` (or
`--dry-run` for the plan). It builds both arms itself (OFF = fe7a30174~1, ON = HEAD or later; git worktree +
cmake, nice -n 19, under BUILD_ROOT, cleaned up on exit unless KEEP_BUILDS=1), runs the engine's own
one-shot mode at upstream's measured configuration (temp 1.0 / top_p 0.95 / top_k 20, --spec-k 2, seed 42,
128 tokens, --print-text) in interleaved order-rotated pairs plus one greedy (temp 0) run per arm, and prints
per class the two lines the PORT-RESULTS grading needs:

- **exactness**: the token lines ("T <id>"), the DONE line's produced/finish/d_acc/d_off (the draft counts —
  upstream's "the same drafts kept with fixed seeds") and the answer text identical across the arms ==
  bit-identical; a mismatch prints the first divergence. (No KL: the dists are the same doubles by
  construction — §2; the tokens are the gate.)
- **speed**: the engine's own "ling stat: decode ... (X t/s)" line, sampled decode, on vs off, the averages
  and the delta %, plus a suggested POS/NEU/NEG grade (the manager's call; exactness is the precondition).

Host classes (Ken's 12-07 rule) — which apply and why:

| Class | Applies? | What to run |
|---|---|---|
| T4 sm_75 (CUDA) | YES — Ling runs on T4 (docs/MODELS.md: sm_61+, the T4 takes the tensor-core kernels) | `run.sh t4` |
| RX 9070 XT gfx1201 (HIP) | YES — Ling's HIP build, the 9070 XT row of docs/MODELS.md (the closest class to upstream's gfx1100 measurement) | `run.sh gfx1201` |
| P40 sm_61 (CUDA) | YES — Ling is sm_61+ (the P40 takes the FP32/DP4A kernels; needs a CUDA 12.x toolkit for sm_61) | `run.sh p40` |
| Mac Metal | N/A — Ling has no Metal path (docs/MODELS.md's Ling row is NVIDIA + AMD only); the script refuses the class | nothing |

Beyond the script: the real CUDA sm_75 build of saguaro-ling is the first compile gate on this tree for the
ported file (the hunk is host code, but the file is CUDA — nvcc never saw it here); optionally
tools/hip_syntax_check.py's gfx1100/gfx1201 configs and the Windows syntax check (§3's gap). Upstream's own
speed figure (+18%, 106.1 -> 125.5 tok/s) is on 3x RX 7900 XTX (gfx1100) with --spec-k 2; the sampler's row
cost is host-side CPU work, so on the launch-bound T4/P40 boxes the end-to-end effect may be smaller — that
is exactly what the per-class A/B grades, and the plan's rule wants the number per class, not upstream's.

## 6. Open questions

1. **The speed figure per class is unmeasured here** — upstream's +18% is gfx1100's; the T4/P40/gfx1201
   numbers come from the manager's run.sh passes (the change is host-side, so the win scales with how much of
   the decode the sampler's row cost was; a verify-heavy --spec-k 2 run shows it most, which is why the script
   uses --spec-k 2).
2. **NaN logits** (§2's disclosed edge): not bit-identical, judged out of scope (the state should not exist;
   upstream's verification is finite). If a future port ever touches the penalty or logit paths, revisit.
3. **PR #1521 is open upstream.** If upstream revises it before merging (the head could move), re-diff
   645a57368 against the new head; the port's fidelity claim is against 645a57368 as fetched 2026-12-07.
4. **"Target 1.3.6"**: VERSION stays 1.3.5-dev (§1). If the manager wants the CHANGELOG line and the version
   note at the 1.3.6 merge, that is merge/release-time work (the house's), not owed by the port.
5. **The 10,800-case host equivalence** the survey lists as a CPU-only batch for the manager (§8 of the
   report): it is upstream's own verification, not a shipped test; our harness (§2) is the in-tree-runnable
   equivalent and stays under scratch/ per the ple-reader precedent. If the manager wants it as a permanent
   gate, the harness is ready to promote into tests/ + CMake (the mm3_sampler_test pattern) — not done here
   because the plan's "port EXACTLY" covers the one file upstream touched, and upstream shipped no test.

## 7. Disclosures

- No GPU of any kind was run: no CUDA/HIP test binary, no engine run, no nvidia-smi; nothing outside the
  worktree was read, listed or written (the source report was recovered from this repo's git history, the PR
  head fetched from the worktree's own origin remote into its own .git — the plan names that remote as the
  port source; the plan's cited /data/llm/... paths were not opened).
- One in-command `cd` slip during the scratch extraction (scratch/port-ling-topk did not exist yet in the
  relative path the command then used): the command failed on its own relative paths, the shell reset to the
  worktree root for the next call (verified with pwd), and the extraction was redone without any cd — no
  out-of-worktree access resulted, disclosed the way the sibling reviews disclose theirs.
- The first ling_unit_test run wrote its own temp files to /tmp through the test's temp_directory_path(); the
  recorded run is the re-run with TMPDIR inside the worktree (the house way — the mmap-page-bound port's
  harness did the same). No /tmp path was read or listed by me.
- scratch/ stays uncommitted (gitignored, the house way); the REPORT is force-added past the shared
  info/exclude that names REPORT-*.md, the house way per 4bc50970d / f4d69c537 / e7aedc796;
  PLAN-port-ling-topk.md stays uncommitted per the plan and the precedent those commits recorded.
- Named-path commits (git add of the one changed file, never git add -A); no Co-Authored-By / Claude-Session /
  Assisted-by lines (upstream's own Co-Authored-By trailer on 645a57368 is theirs; ours none per the house
  rule); the commit message carries the "(upstream 645a57368, ported)" citation.
- serve/qfn_engine.py untouched (no engines/qfn/serve/server.py change; tools/saguaro/extract_qfn_engine.py
  owes no regeneration); no sub-agents; no git stash; no pkill -f / pgrep -f; relative paths only.