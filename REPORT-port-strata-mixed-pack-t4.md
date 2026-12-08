# REPORT-port-strata-mixed-pack-t4

Task: `PLAN-port-strata-mixed-pack-t4.md` — port top-10 item 4 of
`REPORT-up-strata-1207.md` ("fused-prefill coverage for the mixed-format Unsloth packs
on T4": commit `f0193c5da` STRATA_PF_FUSED_KQD + PR #8661 STRATA_PF_FUSED_SM75) onto
`saguaro/dev`.

**Verdict: NO CODE CHANGED. The cited item does not apply as a port of the cited
commit(s)/PR.** The verification the report itself asks for ("the sm_75 Q4_K-down
coverage is the gap to verify") shows the gap is far larger than the report's wording
implies, and the cited PR's diff is not readable under the run rules. Details, evidence
and what a real port would require below. No GPU was run; nothing outside the worktree
was read, listed or written.

## 1. The cited source

The plan's source path (`/data/llm/saguaro-q1-up-strata-1207/REPORT-up-strata-1207.md`)
is outside the worktree, so per the run rules the report was recovered from this repo's
own git history instead: `git show saguaro/q1-up-strata-1207:REPORT-up-strata-1207.md`
(commit `14085eb51`) into `scratch/REPORT-up-strata-1207.md`. Item 4 (lines 81-91) reads,
in part:

> *Backend*: QFN CUDA sm_75. Our moe_fused_iq.cu already fuses the IQ formats and carries
> an Aurora Q4_K/Q5_K path **HIP gfx11 only** (moe_fused_iq.cu:91) — the sm_75 Q4_K-down
> coverage is the gap to verify. *Numerics-changing* (opt-in; the golden above is the
> template). *Effort*: medium (~16-24 h). *Risk*: medium.

The report's own structural note (line 5) is decisive for scope: "Strata's current Qwen4
engine is engine/src/q4lite ... a different codebase from our engines/qfn ... so a q4lite
commit/PR is a re-implementation onto QFN, not a patch that applies."

## 2. The verification ("the gap to verify") — our tree's actual state

All line numbers are `engines/qfn/src/prefill/moe_fused_iq.cu` unless stated.

### 2a. The sm_75 (Turing) fused path covers only the Q2_0 / Q2_0 pair

- `:1198` — `bool t75 = false;   // Turing (SAGUARO_PF_FUSED_SM75): the Q2_0 / Q2_0
  layers only (what was set up and checked there)`
- `:1306-1316` — `dev_info()`'s sm_75 branch (`major == 7 && minor == 5 && sm75`) sets up
  only `setup_one<T_Q2_0, true>` and `setup_one<T_Q2_0, false>`; the comment at `:1310`
  says the codebook formats "do not fit 64 KB at 4 warps a row".
- `:1433` — `native_supported()`: `if (d.t75 && (gu_type != T_Q2_0 || d_type != T_Q2_0))
  return false;` — on Turing every pair except Q2_0/Q2_0 is refused.

### 2b. The K-quant fused path is HIP-only, on no CUDA architecture

- `:91` — the Aurora comment the report cites: "Aurora (opt-in, HIP gfx11 only): Unsloth
  UD-Q4_K_XL's experts - gate/up Q4_K (one layer Q5_K), down Q5_1 (five layers Q8_0)."
- `:1340-1350` — `gu_covered()`: `T_Q4_K` / `T_Q5_K` appear only inside
  `#if defined(__HIPCC__)` and only under `kq_on()` (SAGUARO_PF_FUSED_KQ).
- `:1351-1357` — `d_covered()`: on CUDA only `T_Q2_0` / `T_IQ4_NL`; `T_Q5_1` / `T_Q8_0`
  only inside `#if defined(__HIPCC__)` + `kq_on()`.
- `:1312, :1317-1319` — the CUDA `setup_one` calls set up only Q2_0 (gu+down), IQ2_XXS,
  IQ2_XS, IQ2_S, IQ3_XXS, IQ3_S, IQ4_XS (gu) and IQ4_NL (down). **No K-quant instance is
  ever set up on CUDA.**
- `:1455-1531` — the K-quant launch dispatch (`native_w11_kernel`, the Aurora WMMA kernel,
  incl. `case T_Q4_K` / `T_Q5_K` at `:1510-1511` and `T_Q5_1` / `T_Q8_0` at `:1523-1524`)
  sits entirely inside `#if defined(__HIPCC__)`.
- `:1538-1548` — the CUDA launch dispatch (`native_kernel`) launches only the IQ formats
  and Q2_0 / IQ4_NL. **No K-quant is ever launched on CUDA.**
- The K-quant decode / code-sum / WMMA machinery (`:321-370` decode, `:917`/`:965` the
  minimum-term code sums) lives in the HIP `native_w11_kernel` body (`:855-974` and the
  `moe_f16_kq.cu` / `moe_f16_kq_qwen4.cu` files), not in the CUDA `native_kernel`.

### 2c. The consequence, confirmed in the dispatcher

`engines/qfn/src/prefill/prefill.cpp:302-315` (`fused_ring()`) states the rule and names
the exact case: "a layer the native kernels do not cover (Unsloth UD-IQ4_XS's Q8_0 down
projections) would run MMQ in them ... A pack with such a layer keeps MMQ's buffers."
So on our tree the mixed-format packs (UD-IQ3_XXS, UD-Q4_K_XL, UD-IQ4_XS — whose gate/up
and down formats differ and include K-quants) run their K-quant layers on MMQ / the int8
dp4a kernels on CUDA, on every architecture including sm_75.

**Conclusion of the verification:** the report's framing ("the sm_75 Q4_K-down coverage is
the gap") understates the gap. Our CUDA fused path has **no K-quant coverage at all** —
not merely on sm_75, but on sm_80+ either. The K-quant fused path exists only as the HIP
Aurora implementation. The "sm_75 Q4_K-down" gap is one slice of a missing whole.

## 3. Why the cited item does not apply as a port

The plan says to "port EXACTLY what the upstream commit(s)/PR do onto our tree", and for
MIT code (Strata is MIT — report §7.5, "License is clean") to port rather than re-implement
from the description. That is not satisfiable here:

1. **`f0193c5da` is an increment on a base our tree does not have.** Its exact diff is in
   the object store (`git show f0193c5da`; 14 lines in `engine/src/prefill/moe_fused_iq.cu`).
   It adds the `(IQ4_XS gate/up, Q4_K down)` pair under `kKqDownGeo` (the q4_lite shape),
   behind STRATA_PF_FUSED_KQD, and explicitly excludes Turing (`!d.t75`). It builds on the
   q4lite K-quant fused base added by the earlier commits `cc169b5ea` (Q4_K/Q5_K gate/up +
   Q5_K/Q6_K down instances), `b1808a0f4` (Q6_K gate/up + Q6_K down) and `0f5334576`
   (per-architecture KQD defaults) — all in the object store, all dated 2026-12-04, all
   increments on that base. Our tree's CUDA fused path has none of that base (§2b), so
   there is nothing for `f0193c5da` to increment. Porting it "exactly" would first require
   building the uncited K-quant CUDA base — a separate, much larger effort the cited commit
   does not describe.

2. **PR #8661's diff is not readable under the run rules.** Its head commit is not in the
   object store: all 23,848 commit objects were enumerated (`scratch/all_commits.txt`) and
   searched; no commit message references `#8661` / `pull/8661`, and no ref
   (`git for-each-ref`, `git show-ref`) names it. The plan's cited clone locations
   (`/data/llm/ref/`, the `saguaro-dev-merge` origin remote) are outside the worktree or
   not present as remotes (`git remote -v`: fork / origin / saguaro — none is
   Niko1221/Strata), and the run rules forbid reading or writing outside the worktree, so
   the PR cannot be fetched. The report describes PR #8661 only in prose ("the IQ3_S /
   IQ4_XS / Q4_K / Q5_K / Q6_K **downs** so all 40 layers of UD-IQ3_XXS and UD-Q4_K_XL run
   fused on sm_75"); for MIT code the plan says to port exactly, not re-implement from a
   prose description, and an unreadable diff cannot be ported exactly.

3. **The feature is numerics-changing and cannot be proven correct this session.** The
   report marks it "*Numerics-changing* (opt-in; the golden above is the template)" and the
   plan requires numerics-changing work behind a default-OFF switch with the repo's exact
   golden/KL gates as the proof. Those gates are GPU runs, which this session is forbidden
   from making ("leave GPU tests to the manager"). A from-scratch K-quant CUDA fused path
   (the report's own estimate is 16-24 h for the increment alone, and our tree's divergence
   makes the base build larger) shipped unverified would be a large, risky, numerics-changing
   diff with no way to prove it here.

Putting these together: the cited item cannot be delivered as a port of the cited
commit(s)/PR. Delivering its *functionality* (mixed-format packs fused on T4) would be a
new-feature build — the K-quant CUDA fused prefill path our tree lacks entirely — plus the
unreadable PR #8661's sm_75 downs. Per the plan's conditional logic ("answer that first in
a REPORT and stop if it does not apply"), the port is stopped here and this report is the
answer.

## 4. What a real port would require (for the manager to scope)

If the manager wants the functionality, the work is a new feature, not a port of the cited
increments:

1. Build the K-quant CUDA fused base in `native_kernel` (setup in `dev_info`, coverage in
   `gu_covered`/`d_covered`/`native_supported`, launch dispatch in `experts_native`) for
   the K-quant gate/up (Q4_K, Q5_K, Q6_K, Q8_0) and down (Q4_K, Q5_K, Q5_1, Q6_K, Q8_0)
   formats — the counterpart of q4lite's `cc169b5ea`/`b1808a0f4` base and of the HIP
   Aurora path that already exists here.
2. Add `f0193c5da`'s increment: the `(IQ4_XS gate/up, Q4_K down)` pair, the IQ4_XS
   gate/up epilogue writing the code sums the Q4_K down's minimum reads, and the
   `d.kqd4`/`occ_kqd4` instance.
3. Add PR #8661's sm_75 coverage (IQ3_S / IQ4_XS / Q4_K / Q5_K / Q6_K downs, the 128-row
   WW-2 instances that fit Turing's 64 KB, `t75_pair_ok`-style gating) — **requires
   obtaining the PR's diff first** (it is not in the object store).
4. Behind a default-OFF switch (numerics-changing), with the golden/KL gate (the report's
   36-probe top-1/KL template, `tools/qfn/kl.py`) as the proof before any default flip.

## 5. GPU checks owed (none run here — no GPU, no engine, no nvidia-smi)

None are owed by this run, because no code changed. If the port in §4 is attempted, the
manager's card batch would be, per the plan's 12-07 per-host-class rule:

- **T4 (sm_75, CUDA)** — the primary class: the mixed packs (UD-IQ3_XXS, UD-Q4_K_XL,
  UD-IQ4_XS) prompt tok/s fused vs off, and the 36-probe golden top-1/KL gate (the report's
  template: UD-IQ4_XS 0.96910/0.021524 -> 0.97031/0.020915, flips 2 -> 0 of 4,659).
- **RX 9070 XT (gfx1201, HIP)** — build only for this change (the K-quant path is already
  HIP; a CUDA-side base build does not touch it), unless the base build is shared.
- **P40 (sm_61, CUDA)** — build only (the fused path is sm_75+; Pascal keeps MMQ).
- **Mac Metal** — not applicable (CUDA/HIP source).

## 6. Open questions

1. **PR #8661's diff.** It is not in the object store and cannot be fetched under the run
   rules. If the manager can place the upstream clone (or the PR's head commit) inside the
   worktree, the sm_75 half of §4 becomes portable; until then it is prose only.
2. **Scope decision.** §4 is a new-feature build (the K-quant CUDA fused base), not the
   cited increment. Whether it is worth scheduling is the manager's call; the report's
   16-24 h estimate covers the increment on q4lite's existing base, not building the base
   on ours.
3. **The report's gap wording.** Item 4's "the sm_75 Q4_K-down coverage is the gap to
   verify" understates the gap (no K-quant on CUDA at all, §2). Worth correcting in the
   survey if it is re-run, so the next reader does not scope this as a small port.
4. **Whether the HIP Aurora path is the intended donor.** Our tree already has a working
   K-quant fused path on HIP (`native_w11_kernel` / `moe_f16_kq.cu`). If the goal is T4
   speed specifically, a CUDA base build (§4.1) is the only route; if a HIP-side answer
   would do, that is a different (already-present) path and out of this item's scope.

## 7. What changed, files, tests run and their results

- **What changed:** nothing in the tree except this report. No engine code, no build, no
  switch, no card script (there is no ported change to grade, so the plan's per-host-class
  card-script rule has nothing to run). `serve/qfn_engine.py` and `serve/` untouched (the
  generated-file rule is not engaged). `saguaro.py` / `VERSION` / `CHANGELOG.md` untouched.
- **Files:** this report (`REPORT-port-strata-mixed-pack-t4.md`, committed named-path with
  `-f` past the shared `info/exclude` that names `REPORT-*.md`, the house way). Working
  data under `scratch/` (gitignored, not committed): `REPORT-up-strata-1207.md` (the
  recovered cited report), `042f91a3f.diff` and `7fc188c0b.diff` (the two readable Turing
  K-quant / IQ commits, read for context), `all_commits.txt` / `moi_commits.txt` /
  `e_moi_commits.txt` / `prefill_commits.txt` (the object-store commit enumeration used to
  confirm PR #8661's absence), `find_commits.py` (the search helper).
- **Tests run:** CPU-only, no GPU, no engine, no nvidia-smi, no build (no code change).
  The "tests" were the verification reads and searches, all in-worktree, relative paths
  only:
  - recovered the cited report from git history (`git show saguaro/q1-up-strata-1207:...`)
    and read item 4 — result: the item is marked PORT, backend QFN CUDA sm_75, gap "to
    verify", numerics-changing.
  - located the upstream commits in the object store (`git cat-file -t`): `f0193c5da`,
    `cc169b5ea`, `b1808a0f4`, `0f5334576`, `042f91a3f`, `7fc188c0b` all present; read
    `f0193c5da`'s diff — result: a 14-line increment on the q4lite K-quant base, excludes
    `t75`.
  - enumerated all 23,848 commit objects and searched their messages for `#8661` /
    `pull/8661` / `8661` — result: no commit references PR #8661; `git for-each-ref` /
    `git show-ref` / `git remote -v` — result: no Strata remote or PR ref. PR #8661's diff
    is unavailable.
  - read our tree's fused path (`moe_fused_iq.cu` `dev_info` / `gu_covered` / `d_covered` /
    `native_supported` / `experts_native`, and `prefill.cpp` `fused_ring`) — result: the
    CUDA fused path has no K-quant coverage on any architecture; the K-quant path is HIP
    only; sm_75 covers Q2_0/Q2_0 only (§2).
- **Commit:** this report only, named-path, `git add -f` (the shared exclude names
  `REPORT-*.md`), no `Co-Authored-By` / `Claude-Session` / `Assisted-by` lines. The PLAN
  file stays uncommitted per the plan's rule. No sub-agents, no `git stash`, no
  `pkill -f` / `pgrep -f`.