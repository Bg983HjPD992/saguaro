# REVIEW-RESULT - port-ds4-norm-fusion

**MERGE**

Reviewed `git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` (one commit, 6b5dc9d7f0: adds only
REPORT-port-ds4-norm-fusion.md, 138 lines; no code) read-only against PLAN-port-ds4-norm-fusion.md and
REPORT-port-ds4-norm-fusion.md. No GPU touched; no tests run (the plan names no test module and the verdict
changes no code - see below).

## The verdict under review: DOES-NOT-APPLY (ALREADY-HAVE) - upheld

The report's central claim - the DS4 HC rms_norm + mixes-GEMM fusion (ik_llama #3088/#3089/#3135) is already in
the tree as `hc_mix` and is the DEFAULT decode path - was verified citation by citation against the tree:

- One-pass fused computation: `hc_mix_value` (src/ds4/ds4_kernels.cu:426-441) accumulates `acc = h_t . fn[m]`
  (the mixes-GEMM dot) and `ss = sum(h_t^2)` in ONE loop over `h` (:431-436), reduces both with `block_sum`
  (:437-438), returns `acc * rsqrtf(ss/hcdim + eps)` (:440) = `fn @ rms_norm(h)` - exactly upstream's
  `W*(x/r) = (W*x)/r` identity (the norm has no weight). Confirmed.
- Fixed-order deterministic reduce: `block_sum` (src/ds4/ds4_kernels.cu:156-172) - per-warp `shfl_xor` butterfly
  then a fixed-order sum of the per-warp partials, no atomics. Confirmed.
- Kernel/launcher: `hc_mix_kernel` (ds4_kernels.cu:442-449, one block per (mix, token)), `hc_mix`
  (ds4_kernels.cu:4473-4475, grid `(n_mix, T)`). Confirmed.
- Default-on: `layer()`'s else branch calls `hc_mix` (src/ds4/ds4_model.cu:27885) with the opt-in flags off by
  default - `hc_fuse = false` (ds4_model.cu:1814), `hc_msn_on = false` (ds4_model.cu:1831), `hc_ms = 0`
  (ds4_model.cu:2259) so `hc_mix_split_on` is false (ds4_model.cu:2262-2264); the "opt-in until measured" comment
  is at ds4_model.cu:2257. Confirmed.
- Opt-in fusions reuse the same fused value: `hc_mix_split_kernel` (ds4_kernels.cu:544), `hc_msn_kernel`
  (ds4_kernels.cu:690, hc_mix blocks at :727). Confirmed.
- ERNIE layer path (ds4_model.cu:27808/:27816) and the final head (ds4_model.cu:27484) also use `hc_mix`.
  Confirmed.
- Row shape: `kWin = 16` (src/ds4/ds4_kernels.cuh:22), verify window T <= kWin (ds4_model.cu:1825) - inside
  upstream's <=32-row target. Confirmed.
- Prompt/chunk path correctly NOT fused: `hc_mix_chunk` (ds4_model.cu:6976-6986) = `cublasSgemm` + separate
  `hc_mix_scale` (kernel ds4_kernels.cu:4107), used only by `layer_chunk` (ds4_model.cu:21972) at :22015/:22264.
  Confirmed.
- The #3089 pre-Sinkhorn half and the load-time byte comparisons: `hc_fuse_check` (ds4_model.cu:16127, called
  :6040-6041), `hc_msn_check` (defined ds4_model.cu:15995, called :6043), the "compares the two paths byte for
  byte" comment (ds4_kernels.cu:611-612), CHANGELOG.md:342 (`SAGUARO_DS4_HC_MSN` listed as an existing
  one-launch fusion). Confirmed.
- Source-report provenance: `git show 0a22a7d0aa:REPORT-up-forks-1213.md` carries the I4 section at its line 207
  and lines 275-281, matching the PLAN's excerpt; the copy in scratch/ is gitignored (.gitignore:22) and not
  committed, and the report was read from THIS repo's history, not the out-of-tree path. Confirmed.

The judgment call - that a present fusion plus a disclosed parallelization difference means no port - is sound.
The plan's action was "replicate their fixed-order final reduce first, then a parity run"; the fixed-order
deterministic reduce already exists (`block_sum`), the fusion exists, and it is default-on like #3135. The one
real difference (upstream's split-K partial/final shape vs our block-per-(mix,token) with a full-`hcd`
`block_sum`) is parallelization only - same fusion, same determinism class, same values - and the report
discloses it explicitly (REPORT:91-100) rather than burying it. The parity gate (greedy 8/8) presupposes a
missing fusion; with none, the plan's DOES-NOT-APPLY branch ("if we already have it ... no code") applies. The
source report's "NO counterpart" was a name-search miss (`rms_norm_mul`/`rms_mm`/`norm_mul_mat` vs our
`hc_mix`), correctly diagnosed at REPORT:77-89.

## Brief checklist

- Correctness bugs: N/A - the diff is one markdown file; no code, no generated file (serve/qfn_engine.py and
  serve/server.py untouched), no NOTICE.md/CHANGELOG/VERSION changes.
- Behaviour with the feature OFF unchanged: N/A - no switch, no code path touched.
- Locks / threads / stdout interleaving: N/A - nothing added.
- Generated file discipline: N/A - no generated file changed.
- Tests that exercise the change: the plan names no test module, and the report correctly runs none, stating why
  (REPORT:107-112): the tree's HC parity checks (`hc_fuse_check`, `hc_msn_check`) run at model load ON the card,
  not off-card. Consistent with the run brief; nothing owed CPU-only.
- Paths outside the repo: none - the cited source report came from this repo's git history (`git show`). No
  secrets. scratch/ holds only the gitignored copy and a commit-message temp.
- Commit hygiene: single commit, named path only, no `git add -A`, no Co-Authored-By / Claude-Session /
  Assisted-by trailers (verified), author Ken Sanislo.

## Findings by severity

None at HIGH/MEDIUM. NITs (record only, no action required):

1. NIT - REPORT:73 cites `hc_msn_check` at ds4_model.cu:6043, which is the call site; the definition is at
   ds4_model.cu:15995 (the sibling citation for `hc_fuse_check`, :16127, is the definition). Cosmetic.
2. NIT - REPORT:66 cites `hc_mix_scale` as ds4_kernels.cu:4107-4122 (the kernel); the launcher the chunk path
   actually calls is ds4_kernels.cu:4502-4503. Cosmetic.

## GPU tests left to the manager

None owed by this run - there is no port to gate. The report lists one optional future GPU item as a manager's
call, not a debt (REPORT:114-121): split-K mixes A/B on mangonel/paul (DS4), arms = fused-mixes default vs
split-K, shapes = decode T=1 and verify T <= kWin (<=16 rows), bar = greedy 8/8 identical plus a tok/s win,
reject if parity fails.

## Verdict

MERGE. The DOES-NOT-APPLY verdict is evidence-backed at file:line, the one real difference is disclosed and
correctly classified as throughput-only, the run honored every constraint (CPU-only, in-worktree, no code,
no attribution trailers), and the diff is the report and nothing else.