VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - pin-free-inventory (the llama.cpp pin's usage inventory + replacement sizing)

Read-only review of `git diff 16db01c3afc789de9333b71beee67760b140a1d2..HEAD` (one commit `0b474a7902`,
2 files, +522/-0: `REPORT-pin-free-inventory.md` + `QUESTIONS-pin-free-inventory.md`) against
PLAN-pin-free-inventory.md and the report. The change is documentation only: no code, no build files, no
tests, no serve/ - so the correctness/locks/threads/stdout/generated-file checks are trivially satisfied
(the diff touches no `.py`, `.cu`, `.cpp`, `.h`, `CMakeLists.txt` or workflow file), and the plan's own
constraint (line 1: "NO code, no card") held. Working tree clean at review time; the review re-ran no test
modules because the plan names none (it forbids code and card work); no GPU, no engine, no nvidia-smi.

## Verdict

MERGE-WITH-NITS. The plan's three numbered items are all delivered with the file:line granularity the plan
asks for, both named deliverables exist (each QUESTION with a recommendation), and the plan's commit clause
("Commit those two files only") is honoured exactly (the commit's diff is those two files, nothing else).
The substantive citations were re-verified against the tree and hold (below). One nit: the report's headline
header-include counts (the "exact recount" of the plan's 106) do not reproduce from the tree and are
internally contradicted by the coder's own scratch record - a documentation-accuracy issue that changes no
conclusion of the inventory (N1). Nothing required is unkept, so this is not FIX-FIRST.

## What was re-verified (this review, against the tree at HEAD)

- The pin: `3cf03257f219afbe7334045ff7c6a06ac68c627d` recorded in `third_party/ggml/VERSION.txt:1` and
  `engines/qfn/third_party/ggml/VERSION.txt:1` with the dated line the report quotes.
- All 7 fetch/checkout sites at their cited lines: `CMakeLists.txt:2541-2547` (FetchContent maya_llamacpp,
  MAYA_GGML_DIR override :2537-2538), `cmake/metal_backend.cmake:37-45` (override :33),
  `engines/qfn/CMakeLists.txt:2529-2535` (override :2525-2526),
  `engines/qfn/metal/CMakeLists.txt:90-108` (required checkout, FATAL_ERROR ~:97-99, GGML_METAL OFF),
  `setup.py:30-31, 773-796` (LLAMA_CPP_COMMIT + get_llama_cpp's zip), `tools/vision/CMakeLists.txt:13, 88`,
  `engines/qfn/tools/vision/CMakeLists.txt:19, 110`.
- The 6 CI checkouts in 3 workflow files: `.github/workflows/tests.yml:24, 136, 172` (jobs python/cpu-ctest/
  qfn-hip-compile, each `ref:` at the pin), `macos.yml:27, 137` (metal/qfn-metal), `windows.yml:58-72` (the
  tarball cache keyed on the full sha + the codeload download/unpack).
- The 7 modification mechanisms: patch line counts verified (`mmq-fused-swiglu.patch` 1247,
  `metal-sparse-mla.patch` 393, `metal-allocator-free-blocks.patch` 13,
  `engines/qfn/cmake/strata_ggml_tq_overlay.cmake` 220); the GLU patch's fail-soft at `CMakeLists.txt:2738-2742`;
  the allocator patch's fail-closed at `cmake/metal_backend.cmake:76-86`; the TQ overlay wired at
  `engines/qfn/CMakeLists.txt:2677+` with the option ON at `:156`; the fingerprint gate's known hash
  `36e4dc71...` at `engines/qfn/CMakeLists.txt:2782`; the two mtmd tower patches run at `saguaro.py:6165-6170`;
  the no-pad clip.cpp copy's rationale (cosine 0.18) at `engines/qfn/tools/vision/CMakeLists.txt:113-118`.
- The link targets, spot-checked: `maya_kernels_cpu` links ggml-cpu/ggml-base at `CMakeLists.txt:2600`;
  `maya_mmq` (CUDA) sources + the 17-type foreach (16 + q5_0 opt) at `:2751-2765`, maya_prefill/maya_engine
  link it at `:2766-2770`; `strata_kernels_cpu` at `engines/qfn/CMakeLists.txt:2592`; `strata_mmq` at
  `:2726+`; the w4a4 12x->12xa comment at `:2756-2760`; `saguaro_kq` DSO at `:2858-2872` with the FP16-prompt-
  path fallback comment at `:2850-2852`; `saguaro_kq_tab` links ggml-base at `:2916`; the HIP wave32 link at
  `:3118`; `strata_metal_host` links ggml-cpu/ggml-base at `engines/qfn/metal/CMakeLists.txt:140`;
  `MAYA_VISION_TOWERS = glm5next;inkling2v;qwen2vl;qwen3vl` at `tools/vision/CMakeLists.txt:67`;
  `strata-vision-gguf-test` links llama at `engines/qfn/tools/vision/CMakeLists.txt:191`.
- The dev-tool/python edges: `tools/llm_logits_dump.cpp:76` and
  `engines/qfn/tools/qwen4_dmtp/dump_dmtp_taps.cpp:58, 157` (`llama_model_load_from_file`),
  `tools/_paths.py:15-16` (gguf_py), `engines/qfn/tools/iq_fixture.py:38-40` + `iq_pack.py:116, 123` (gguf imports).
- The native-side claims that carry the gap analysis: `rows_match_ggml` at
  `src/kernels/cpu/native_expert.cpp:42`, the pick at `:106`, the MSVC Q5_K-contraction fallback at ~`:132`,
  the stderr mismatch line at `:135-137`, the Q2_K AVX1 exclusion at ~`:173`; the AVX-512 8-type list at
  `src/kernels/cpu/iq_avx512.cpp:404-405`; `iq256_supported` (incl. type 29) at `src/kernels/cpu/iq_avx2.cpp:817`;
  the bit-exact-by-construction header at `engines/qfn/src/kernels/cpu/kq_avx2.cpp:1-12`; the ~2.3x trellis
  measurement at `engines/qfn/src/kernels/cpu/tq_avx2.cpp:10-12`; `ggml_cuda_host.cu` at 232 (maya) / 148 (QFN)
  lines; `turing_mma_available` called at `src/prefill/moe_mmq.cu:180`; `ggml_cuda_info`/`smpbo` used at
  `engines/qfn/src/prefill/moe_mmq.cu:467-470`; `gguf_init_from_file` at `src/metal/glm_metal_load.cpp:125` and
  `src/metal/glm_metal_dflash.cpp:103`; `sm75_mma_test.cpp`'s four CPU checks incl. the "judged on the card with
  tools/qfn/kl.py" clause at `engines/qfn/src/kernels/sm75_mma_test.cpp:18-25`; the SVE1 record comment at
  `engines/qfn/src/program/generate.cpp:17204`; the DS4 no-tower refusal at `src/ds4/ds4_main.cpp:1902`;
  `qfn_gguf_reader.py:1-8` ("no ggml, no gguf-py", the type-42 rationale); `mm3_gguf_host.hpp:1-3`;
  `docs/AMD_SAGUARO.md:159` and `docs/SETTINGS.md:2525` (the SAGUARO_Q8_SM60 KL precedent) as cited.
- The 5 pin-`gguf.h` consumers: the recount returns exactly the 5 files the report lists
  (`src/metal/glm_metal_impl.hpp`, `engines/qfn/tools/vision/gguf_meta.h` + `strata_vision.cpp`,
  `tools/vision/maya_vision.cpp`, `tests/ds4_gguf_expert_bench.cpp`). src+engines include count: 99, as claimed.
- The binding decision sources: `ref/DECISIONS-ken-metal-unify.md:25-29` (Ken's quote, the order, "ggml-common.h
  layouts may stay", the 1.4 registry line at :29), `ref/ARCH-saguaro.md:398+` (4.1's Capabilities/registry
  design) and `:1015-1016` (the generated-file rule naming the kernel registry), `ref/PLAN-migration.md:249`
  (P6's 55-94 h) and `:253` (P6 item 3, the kernel registry). The report's step-0 framing matches these.
- `serve/qfn_engine.py` untouched by the diff (REPORT 3.6's claim), and the report's description of it is
  accurate for this tree: its own header (`serve/qfn_engine.py:1-4`) says "This file is the source: edit it
  directly"; neither `engines/qfn/serve/server.py` nor `tools/saguaro/extract_qfn_engine.py` exists here, so
  the generator rule has no seat in this worktree and no generated file was touched.
- No paths outside the repo and no secrets in either deliverable: every citation is repo-relative; the only
  URLs are the public ggml-org/llama.cpp repo/tarball addresses that already exist in the tree's CI files.
- The commit: exactly the two named files (`git show --stat` = 2 files, +522); no Co-Authored-By /
  Claude-Session / Assisted-by trailers in the message (grep count 0); no `git add -A` evidence (the diff
  contains nothing else).

## Findings (by severity)

### N1 (nit, documentation accuracy) - the header-include counts do not reproduce, and the report contradicts its own scratch record

REPORT-pin-free-inventory.md:100-103 claims, as the "exact recount" of the plan's 106: **113** files across
`src engines include tools serve tests bench` include a `ggml*` header, with ggml.h **71**, ggml-common.h
**34**, ggml-cpu.h **27**, ggml-alloc.h **4**, ggml-backend.h **4**, ggml-common-tq.h **4**. A recount over
the same seven directories (`git grep -lE '#\s*include\s*[<"](ggml|gguf)'`, plus per-header variants, quoted
and angle forms) gives: **129** files total, **111** for the union of the six named ggml* headers, ggml.h
**77** (76 quoted-form-only), ggml-common.h **33**, ggml-cpu.h **28** (27 quoted-form-only), ggml-alloc.h
**4** (matches), ggml-backend.h **4** (matches), ggml-common-tq.h **7**. No pattern tried reproduces 113 or
the 71/34/27/4 breakdown. The coder's own working record disagrees with the report: `scratch/pin-inventory-
notes.md:57, 111` says 113, while `scratch/pin_include_files.txt` lists **129** files - byte-identical to
this review's git-grep set. The parts that carry conclusions are right (src+engines = 99; the 5 gguf.h files
exactly; the library-needed vs layout-only split, spot-verified), and no conclusion of the inventory, the
order, the gaps or the sizing changes with the corrected numbers - hence a nit, not FIX-FIRST. But the
report's selling point is precision ("the exact recount below"), and a future step that seats the registry
against "113 files" would be chasing a number the tree does not have. Fix: correct the counts (or state the
counting pattern that yields them) when the report is next touched; no code impact.

### N2 (info, process description) - the commit message's "the report add -f, the shared exclude's house way" is inoperative here

The commit message says the report was added with
`git add -f` because it sits on a shared exclude. In this worktree `git check-ignore -v` matches nothing for
REPORT-/QUESTIONS-/REVIEW-RESULT (`.git/info/exclude` carries no such entries; `core.excludesFile` unset), so
`-f` was a no-op. Harmless - the deliverable is correct either way - noted only so the manager does not go
looking for an exclude line that is not there.

### INFO

- The report openly corrects the plan's own "106 files" figure (REPORT:100-101, :395-396) rather than
  parrotting it - right instinct; only the corrected numbers are off (N1).
- REPORT 3.6's "serve/qfn_engine.py is untouched by any of this" is verified true for the diff and accurate
  about the tree (see above); the process-ABI contract claim (BGEN/BDONE/BSTOP, SVE1) matches the citations.
- QUESTIONS-pin-free-inventory.md: 10 questions, each with a bolded **Recommendation:** - the plan's "each
  with a recommendation" clause is met; the recommendations are consistent with ref/DECISIONS Q6 (step 0
  inside P6, pieces post-1.4, GLU patch last).

## Checks the brief names, one line each

- Correctness bugs: none possible/seen - the diff is two markdown files; every re-verified citation holds.
- Feature OFF unchanged (byte-identical paths): trivially - no code, no build file, no workflow touched.
- Locks / threads / stdout interleaving: N/A (no code).
- Generated file (serve/qfn_engine.py) changed only via source + generator: the file is not in the diff;
  no generator exists in this worktree (see above); the report's hand-written-source claim matches the file.
- Tests that really exercise the change: N/A - the change has no runtime behaviour; the plan names no test
  modules and forbids code/card work, so "tests run: none" (REPORT:384-386) is the correct disclosure.
- No paths outside the repo, no secrets: verified in both deliverables (above).

## GPU work owed to the manager

None owed by this job (documentation only; nothing was built or executed - the no-GPU rule held
trivially). The per-piece card checks the replacement steps will owe when they are scheduled are listed in
REPORT 3.4 (step 3's vision card check, step 4's Mac gate round `ctest -L gpu-metal`, step 5's card matrix
P40/T4/sm_80+/sm_120/MI50/gfx1100/gfx1201) and were re-checked to exist as tooling paths in the tree
(`tools/qfn/build_hip.sh`, `tools/qfn/kl.py`, `tools/qfn/speed.py`, the prefill test names).

## Plan conformance

Binding sources: PLAN-pin-free-inventory.md items 1-3 + its two-file deliverables + its commit clause. The
plan names no PLAN-UPDATE or RCA; `ref/DECISIONS-ken-metal-unify.md` Q6 (which the plan cites as the
direction) was checked and the report conforms to it (order ggml-cpu -> mtmd -> ggml-metal -> MMQ last,
layouts may stay, registry-as-seam in 1.4).

| item | requirement | status |
|------|-------------|--------|
| 1 | Every use of the pin, with file:line (fetch sites, patches, link targets, header consumers, GGUF readers) | done (0b474a7902, REPORT section 1; citations re-verified, counts per N1) |
| 2 | Per piece: types/ops/backends used, existing native coverage, the gap | done (0b474a7902, REPORT sections 2.A-2.F; spot-verified) |
| 3 | Replacement order (self-contained first, MMQ last), parity method per step, speed bars, card checks, agent-hours, the 1.4 registry's now-vs-later | done (0b474a7902, REPORT sections 3.0-3.6; consistent with ref/DECISIONS Q6 and ref/PLAN-migration P6) |
| deliverables | REPORT-pin-free-inventory.md + QUESTIONS-pin-free-inventory.md, each question with a recommendation | done (0b474a7902; 10 questions, all with recommendations) |
| commit clause | "Commit those two files only" | done (0b474a7902's diff is exactly the two files; no code, no card, per the plan's line 1) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree; the change is
documentation-only, so no SPEC rule's behaviour is exercised - the plan's conformance items above are the
binding list, and all are done).

## Review process notes

- tools/review_lint.py run on this file: OK (verdict line first, Plan conformance table with item rows, the
  rules-checked line present).
- REVIEW-RESULT.md is the only file written and the only file committed by this review; no code edited; no
  tests run (the plan names none); no GPU/engine/nvidia-smi; relative paths only; worktree-contained; scratch/
  used for the recount outputs (gitignored); no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no
  questions asked; no Co-Authored-By / Claude-Session / Assisted-by lines.