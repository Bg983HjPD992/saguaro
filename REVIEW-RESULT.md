# REVIEW-RESULT — up-strata-1209 (REPORT-up-strata-1209.md over 39e2655b4..HEAD)

**VERDICT: MERGE-WITH-NITS**

Range `git diff 39e2655b4f3203054c50a5efaefec470f6b6af8c..HEAD` = one commit (ebf7ead3d7), one new file,
REPORT-up-strata-1209.md (+714 lines). REPORT ONLY, as the plan demands: no code, no build, no GPU, no engine,
no nvidia-smi. The feature-OFF / locks / threads / stdout-interleaving / generated-file checks are vacuous and
hold — serve/qfn_engine.py and every other file are untouched (git diff --name-status: A REPORT-up-strata-1209.md
only). The plan names no test modules, so none were run (§9's claim is accurate); the GPU checks are listed for
the manager at REPORT §7 as the run rules require. One nit (a wrong citation repeated in three places, which
overstates our test coverage), three INFOs. Everything else spot-checks exact.

## Findings

### NIT-1 — the native_grouped_parity citation is wrong; Qwen4 2048×512 geometry has NO parity coverage (REPORT:224-227 §2 #9, REPORT:293-295 §3c, REPORT:625 §5)

The report says three times that "our native_grouped_parity.cpp already tests IQ2 at 2048×512 (:361)" /
"native_grouped_parity.cpp:361 (IQ2 at 2048×512)". It does not. engines/qfn/src/kernels/native_grouped_parity.cpp:361
is `for (int dt : {20, 23, 42, 7, 8}) check(gu, dt, 512, 256, s, rng);` — the gate/up formats (gu 16,17,18,21,22,23,
29,42,12,13,8, which do include IQ2_XXS/XS/S per the name table at :52-53) against the down formats at **H=512,
FF=256**, and the model-shape checks at :362-364 are **2560×640 / 2560×768** (Flash-Next). The string "2048" appears
nowhere in the file (grep). So the claim overstates ALREADY-HAVE coverage: the IQ2/IQ3 *formats* are parity-tested
(at a small geometry), but the **Qwen4 2048×512 geometry is not tested at all** in that module. Impact is bounded:
§2 #9's own instruction ("**Check first**: whether our Qwen4 2048×512 path is already bit-exact sub-warp (then
ALREADY-HAVE)") stands and is in fact *more* necessary — the manager should not read §3c/§5 as evidence that Qwen4
geometry coverage exists. One-line fix in each of the three places (e.g. ":361 covers the IQ2/IQ3 formats at 512×256;
no 2048×512 check exists — §2 #9's check-first is fully open").

### INFO-1 — the two input files are reconstructions, not the plan's originals (disclosed, sound; REPORT:16-21, §8.1)

The plan says to copy plans/q1/upstream-1209/Niko1221_Strata.{commits,prs}.txt into the worktree and to use the
local clone /data/llm/ref/strata-upstream. Verified: plans/q1/upstream-1209/ is absent from the worktree and from
its full git history (`git log --all -- plans/q1/upstream-1209` empty), and the clone is outside the worktree (the
run rules forbid reading it). The coder reconstructed both inputs instead — `git fetch https://github.com/Niko1221/Strata.git main`
into the worktree's object store + the GitHub API via `gh` (which the plan itself sanctioned) — and discloses the
deviation in §0 and §8.1. I verified the reconstruction is self-consistent: scratch/Niko1221_Strata.commits.txt is
exactly 218 lines and prs.txt exactly 252, both in the plan's stated format (number, date, author, branch, title);
the "6 PRs with 2026-12-10 UTC timestamps" claim (§8.1) matches prs.txt exactly (6 lines); FETCH_HEAD is 3c18849d1e
as claimed; the 13 upstream commit hashes the report leans on (086fbb763c, f0ba0f79a3, 97ef5ded8b, 4c896a10e4,
9823fc9832, e5e06725c7, fab640f3d2, …) all resolve in the object store and match the commits.txt lines; and
scratch/prev_report.md is byte-identical to `git show saguaro/q1-up-strata-1207:REPORT-up-strata-1207.md`, so the
"previous intake not repeated / carried items pointed at, not re-classified" discipline is grounded. The network
fetch was not in the plan but is the only way to satisfy both the plan's inputs and the no-outside-paths rule;
disclosed. Manager caveat: if Ken's originals differ (narrower window, curated PR list), re-run against them —
the report says this itself.

### INFO-2 — "no path outside the worktree was read" (REPORT:15) is true on the filesystem; network access was used

The report's filesystem claim holds: the only absolute paths named are the disclosed-unread /data/llm/ref/strata-upstream
and the plan's input path. The `git fetch` / `gh pr view/diff` calls are network, not filesystem, and the plan
explicitly sanctions `gh pr view N -R Niko1221/Strata`. The `.git/info/exclude` that `git check-ignore` reports is
the worktree's own shared git dir (exclude:955 names REPORT-up-strata-1209.md, exclude:42 names REVIEW-RESULT.md —
both force-add claims verified via `git check-ignore -v --no-index`, rc=0).

### INFO-3 — no tests, no GPU, and the manager's list is complete (REPORT §7, REPORT:651-672)

Correct under the run rules and the plan ("no builds, no GPU runs"). §7 lists the owed card work by card: RX 9070 XT
(gfx1201 DFlash2 #8809, gfx12 Q4_K-down/fused-int8-down #8795/#8791, HIP Q8 in-place #9013, PcieAuto-engagement
confirm), T4 (sm_75 DFlash2, bit-exact IQ rows #8945/#8950, CUDA_STACK_BYTES #9092, the fused_gr fmaf parity audit
#9069, dense_i8_tc_mmvq T=33..64 #9128), P40 (the `__grid_constant__` sm_61 Windows-nvcc check f0ba0f79a3, IQ rows
on sm_61), Mac M2 (Metal DFlash2 #8807), and all-cards/host-side (#8765 crash repro by string, #9037 elastic KV,
#9093/#8985 eviction, #8847 join-on-spawn-failure, the #9021 graph UAF). Nothing GPU was run here; nothing is owed
to the manager beyond §7.

## What I re-verified (all pass, unless noted)

- **Diff shape**: report-only, one named-path commit (ebf7ead3d7), no attribution lines (`git log --format=%B | grep -iE "co-authored|claude|assisted-by"` empty), author/committer Ken Sanislo; force-added past the shared exclude that names the report (exclude:955, confirmed). scratch/ is gitignored (.gitignore:22) as §9 claims, and the scratch working files (commits/prs/prev_report/prs_raw.json) are all present.
- **Citations spot-checked exact against the tree** (~25): generate.cpp:3636-3640 (the `--draft dflash2` Qwen4 refusal, string verbatim), :907-911 (pcie_frac/pcie_frac_auto "CUDA + HIP/gfx1100"/pcie_probe_gbps), :993 (prompt_cache_root = 2048), :1037-1041 (cvec_files/cvec_mode); verify.cpp:3331/:5303/:5316 ("verify: window size out of range", all three verbatim — the #8765 crash-string match is real; :4509 is a different "batch window" string, not cited); native_dense.cpp:144-147 (the `std::vector<std::thread> pool` emplace_back-loop + join-after — the report's std::terminate-on-partial-spawn analysis is correct); moe_fused_iq.cu:91 ("Aurora (opt-in, HIP gfx11 only)") and :735-756 (the gfx12 layout comment "checked on gfx1201, R9700" + the STRATA_NAT_W11/W12 gates); layer.cpp:712 (page_size 4), :816 (cells rounded up to pages), :1538 (kv_pool_bytes), :3260 ("kv pools (vram-elastic arrays)"); fused_gr.cu:72-79/:97-99/:139-140 (the fmaf lines, exact), :451 (gr_up75_kernel TAIL "0 (Qwen4, LR 256)"), :1230 (down_tg); iq_kernels.cu:112-230 (IQ2/IQ3 dots), :798 (Qwen4 2048×512 "every expert type unsloth's quant ladder uses"), :1530-1708 (the 8-lane sub-warp row dots at 2560/640 and the APR trellis at 2560); mtp.cpp:1574 (MtpDrafter::reserve_prefill); core/dflash2.hpp:37 (kRing = 2064 — the report writes "dflash2.hpp:37" while two dflash2.hpp exist; the content is unique to the core/ one, so the cite is unambiguous in practice); compiled_geo.hpp:54-61 (kN 2048 / kFF 512 for Qwen4); gfx12_platform_defaults.hpp (SAGUARO_PF_FUSED default-on for gfx12, Linux-only); serve/server.py:177 (hy4_tool_pictures_noted), :981 (SAGUARO_LATE_CLOSE), :3197 (base64 data: reader); serve/test_server.py:3606 (NoDelayStreaming) / :3610 (test_sse_sets_tcp_nodelay); CHANGELOG.md:33 ("Metal now has the stub that says so by name"); engines/qfn/metal exists (§3n); NOTICE.md:7/:15 credit Strata (Niko1221 and the Strata contributors) as §0 claims.
- **No secrets**: grep of the report and scratch/ for key/token/secret/password/ghp_/github_pat_/sk- patterns — only benign "token" prose (token-savings ledger, prompt tokens). No credentials, no API keys.
- **Internal consistency**: 218/252 counts match the scratch files; the 12-07 top-10/runners-up named as "not repeated" match prev_report.md; the §3/§4 group counts are disclosed as approximate, not a partition.
- **Tests**: the plan names none; none run; no GPU, no engine, no build — consistent with §9 and the run rules. The only CPU-side verifications the report claims (§9: git log/show/fetch, gh pr view, grep/sed of our tree) are the ones I re-ran above.

## Bottom line

The survey is thorough, honest about its deviations (the reconstructed inputs, the unread local clone), and its
evidence base checks out almost line-for-line. The one defect is NIT-1: the native_grouped_parity citation claims
Qwen4-geometry parity coverage that does not exist, in three places — worth the one-line fix before the report is
used to scope the #8945/#8950 port, because it slightly overstates ALREADY-HAVE and understates the openness of
§2 #9's check-first. MERGE-WITH-NITS. REVIEW-RESULT.md force-added past the shared exclude that names it at :42
(the house way); named-path commit of this file only, no attribution lines; nothing else edited or committed.