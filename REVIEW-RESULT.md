# REVIEW-RESULT - port-hip-v3-attn (1.3.8, HIP wave32 V3 decode attention, code-only)

**Verdict: MERGE-WITH-NITS.**

Reviewed `git diff 93ab48d277..HEAD` - the port's own three commits (a036032814 the kernel guard + selector,
77de4e73ac the docs + credit, e589d439ac the REPORT), 4 files +154/-7 - against PLAN-port-hip-v3-attn.md and
REPORT-port-hip-v3-attn.md, read-only. (The brief's base cde67168cb..HEAD also carries the int-138b lineage,
which has its own MERGE review record - the prior REVIEW-RESULT.md content, kept in history at 93ab48d277's
commit; this review's scope is the port on top of that base. The plan's base rule holds: a036032814's parent is
93ab48d277 exactly, the ff-only merge the report describes, nothing of the port's lost.) No correctness bug;
one nit (an unintended whitespace change in NOTICE.md) and two INFOs.

## 1. What the port does, verified

- **The guard swap** (engines/qfn/src/kernels/cuda/qsa_decode_attn.cu:364-366): `#if !defined(__HIPCC__)` becomes
  `#if !defined(SAGUARO_HIP_GFX906)` around `attn_chunk_q8_v3_kernel` (:378) + `attn_v3_on()` (:491-514), and the
  same swap at both launch sites (:1104-1109 in `launch_chunks_batch`, :1296-1301 in `qsa_decode_attn_step`).
  Per-backend truth table checked against the build wiring: CUDA (neither macro defined) compiles the kernel
  exactly as before; the HIP wave32 build (`SAGUARO_ENABLE_HIP`, engines/qfn/CMakeLists.txt:92 - gfx1100/gfx1201
  validated, gfx1101/gfx1200 community, the unvalidated list incl. gfx103x at engines/qfn/cmake/hip_backend.cmake:
  13-15) newly compiles it; the gfx906 wave64 compat build defines `SAGUARO_HIP_GFX906=1` (CMakeLists.txt:314/:320,
  the option at :85, mutually exclusive with the wave32 backend at :87-88/:147-148) and compiles neither kernel nor
  selector nor launch check, exactly as at base. The report's audit citations all verify at the base: the guard at
  :364, the kernel at :376 (the plan's :374 is the comment line above it, as the report says), the selector at
  :485-504, the block :364-:505, the launch guards at :1094/:1286 - every line number matches 93ab48d277 verbatim.
- **The preprocessor chains hold on all three backends.** At :1074-1103 the gfx906 query-swizzle block ends in
  `} else` (:1102); with the v3 block excluded on gfx906 it chains to the default dispatch, and on CUDA/wave32 the
  swizzle block is excluded and the v3 block's own `if ... else` (:1105-1108) chains the same way. Site 2
  (:1296-1301) is a plain `if v3 else dispatch`; on gfx906 it reduces to the dispatch alone, as at base.
- **HIP is opt-in only, as the plan's default-off switch requires.** `attn_v3_on()` on HIP returns false unless
  `SAGUARO_ATTN_V3=1` (:499-500); the CUDA device-probe branch (:502-512, `cudaGetDevice` + `strata::sm75_default`,
  Turing default since K1) is byte-identical to the base's (:486-503) apart from the `static int on[16]` declaration
  moving below the env checks - no behaviour change (env==0 returns at :498 before the declaration site; env==1/-1
  probe as before; the move also keeps the array out of the HIP build's unused-variable surface). The
  `saguaro attn-v3:` stderr line (:493-496, magic-static once) is pre-existing and is the parity run's fired-switch
  proof; on HIP it now also compiles, which is the report's section 5 item 2 arm.
- **Feature-OFF is byte-identical.** CUDA: guards were already true there, the selector's CUDA path untouched.
  HIP wave32 with the switch unset or =0: `attn_v3_on()` returns false (:498/:500), the default kernel runs, and
  nothing new prints - the same token stream and the same logs as before the port. gfx906: compiles exactly the
  pre-port set.
- **The kernel is wave32-shaped by construction and its intrinsics are HIP-proven in this very file.** lane = t & 31
  / warp = t >> 5 (:395), the `spt[h][lane + 32]` pair (:447), full-mask `__shfl_xor_sync(0xffffffffu, ...)` in
  warp_sum/warp_max (:36-45) and reduce12_gfx906/reduce8_x (:103-147), THREADS=256 (:33), `__launch_bounds__` -
  and every CUDA name the kernel body uses already appears in code the HIP wave32 build compiles today: `__ldg` and
  `min(` at :173/:177 (the unguarded default `attn_chunk_body`) and :641/:645 (the pre75 kernel, built for wave32
  HIP by the :528 condition), `__expf` at :284-285 vs the kernel's :449-450, `__half2float`/`__ushort_as_half` at
  :63/:300-310 vs :462, `isfinite` at :64. The kernel body itself is untouched by this port - the diff only moves
  guards and comments around it - so the "bit for bit attn_chunk_kernel<1>" claim is the file's own long-standing
  one (:367-377, :98-102, re-read here at :483-490), and the AMD parity run is the gate that tests it, which is
  how the report scopes it.
- **Locks/threads/stdout:** no new lock, no new thread, nothing acquired anywhere; the only output is the existing
  one-line stderr print, once per process, `\n`-terminated - no interleaving surface.
- **Generated files:** serve/qfn_engine.py is not in the diff; the generator pair the rule names
  (engines/qfn/serve/server.py + tools/saguaro/extract_qfn_engine.py) does not exist in this tree (verified) - the
  rule is moot, as the report discloses.
- **Registry/docs:** `SAGUARO_ATTN_V3` already listed at serve/env_switches.py:39 and
  tools/test_repeatable_switches.py:126 (verified; no new switch name, no registry row owed), absent from
  SWITCH-TABLE.md (verified, unchanged). docs/SETTINGS.md:2502's row gains the HIP clause consistently with the
  code (=1 the only way on there, no default until an AMD parity run, the gfx906 compat build does not carry the
  kernel); the table row's pipes are intact. NOTICE.md:51-56 carries the MIT credit (Strata #9519, Copyright (c)
  the Strata contributors) with the honest "no Strata code was copied - the PR is open, its diff unreachable"
  framing, following the tree's #9485 precedent at NOTICE.md:31-32 (verified). The plan's "credit MIT code in
  NOTICE" is met.
- **Open question 4 (the report's, the gfx103x pre75 interaction) verifies in code:** the v3 check at :1105 sits
  ahead of the `STRATA_ATTN_CHUNK_SEL(1, pre)` dispatch (:1118-1121), so on a card where pre75 is built (RDNA2,
  per the :520-523 comment) `=1` replaces it - mirroring CUDA's documented "=1 takes it on ANY CUDA card, where it
  replaces attn_chunk_kernel_pre75" (:483-485). gfx103x is on the unvalidated list; opt-in only; disclosed, no
  action owed.
- **No paths outside the repo, no secrets** in the diff or the three commit messages (the toolchain path appears
  only as a quoted plan string, disclosed as not opened; the github.com credit link matches the tree's existing
  NOTICE convention). No commit carries Co-Authored-By / Claude-Session / Assisted-by trailers (checked all three).

## 2. Tests

The plan's two named off-card modules re-run here, CPU-only, one at a time, under the house interpreter; both
reproduce the report's results: `tools/check_hip_compat.py` rc 0 (every CUDA name/header the HIP build compiles has
a mapping, no inline PTX, no void* arithmetic - log scratch/review-check_hip_compat.log) and
`tools/check_non_linux.py` rc 0 (30 of 31 sources, the 1 skip the tool names itself - mtp.cpp, no llama.cpp
checkout - log scratch/review-check_non_linux.log). hipcc/nvcc/clang++ are absent from this box (re-verified here),
so the report's disclosure stands: the `-fsyntax-only`/device compile of the edited file is owed to the manager's
build. No unit test exercises the kernel itself (it is device code); the gates are the manager's card list below.

## 3. Findings

- **NIT-1** - NOTICE.md:48-49: the port's docs commit (77de4e73ac) added a single leading space to two pre-existing
  continuation lines of the unrelated gfx12-ckpt credit paragraph (" thread's window captures ...", " crash;
  REPORT-gfx12-ckpt-capture.md ..."). Whitespace-only, no rendering change (a one-space indent is not a code block
  and paragraph continuation lines reflow anyway), but it is unintended diff noise in a paragraph this port does
  not touch. Worth reverting in the next docs pass; nothing else in the commit is affected.
- **INFO-1** - the two gates that matter are off-card-untestable and correctly scoped in the report's section 5:
  the HIP compile of the v3 kernel (both shapes - qsa_decode_attn.cu is included by qsa_decode_attn_qwen4.cu with
  SAGUARO_KGEO_QWEN4=1, so both must compile clean on wave32 and the gfx906 build must NOT carry it) and the AMD
  parity A/B. The report's register-pressure silence is fine: qr[8][8] + part[16] + acc[8] is well inside RDNA's
  per-lane VGPR budget at 256-thread workgroups, and the optional speed A/B measures whatever occupancy costs.
- **INFO-2** - the brief's base range (cde67168cb) predates the int-138b merge; the lineage between is already
  reviewed (MERGE, its record kept in history). This review covers the port's 93ab48d277..HEAD only, per the plan
  and the report's own base statement.

## 4. The manager's GPU list (restated; the report's section 5, complete as written)

1. **Compile gate** (needs a GPU box's toolchain, no card run): build engines/qfn three ways -
   `-DSAGUARO_ENABLE_HIP=ON` (wave32, e.g. gfx1201 or gfx1100), `-DSAGUARO_HIP_GFX906=ON`, and CUDA. The first
   must compile `qsa_decode_attn.cu` + `qsa_decode_attn_qwen4.cu` WITH `attn_chunk_q8_v3_kernel` (the file now
   carries it), the second WITHOUT, the CUDA build clean with its path untouched.
2. **AMD parity run (<=5 min on a wave32 card)** - RX 9070 XT / gfx1201 or RX 7900 / gfx1100: an int8-KV Qwen4
   decode, greedy, fixed prompt, twice - run A `SAGUARO_ATTN_V3=0` (or unset), run B `=1` whose stderr must carry
   `saguaro attn-v3: int8 decode attention on the v3 kernel (SAGUARO_ATTN_V3=1)`; the two token streams must be
   byte-identical. If they match, a follow-up (not this port) may decide whether HIP gets a default; if they do
   not, `SAGUARO_ATTN_V3=0` stays the only safe setting and the kernel needs an AMD-side audit before any default.
3. Optional speed A/B on the same card: run B's tok/s vs run A's (the kernel's point is speed).

## 5. Disclosures

- Read-only review: REVIEW-RESULT.md is the only file written (tracked; it replaces int-138b's record whose
  content stays in history), nothing else edited or committed; scratch/review-check_hip_compat.log and
  scratch/review-check_non_linux.log under scratch/ (gitignored at .gitignore:22).
- No GPU touched: no CUDA/HIP test binary, no engine build, no nvidia-smi; the two named check modules ran
  CPU-only, one at a time, under /opt/llm/saguaro/.venv/bin/python.
- No sub-agents, no questions asked, relative paths only, no cd, no git stash, no git add -A; the commit below
  names its file only, no attribution lines.