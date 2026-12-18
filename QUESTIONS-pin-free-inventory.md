# QUESTIONS-pin-free-inventory - the open calls for the manager (each with a recommendation)

Companion to REPORT-pin-free-inventory.md (the inventory and the sizing; section numbers below are that
file's). None of these block the report; each one shapes a step when it is scheduled.

## Q1 - Scope of "no pin": do the vendored layouts and the enum stay forever?

Ken's Q6 (ref/DECISIONS-ken-metal-unify.md:28) says "ggml-common.h layouts may stay". The inventory shows the
layouts are already vendored (`third_party/ggml/ggml-common.h`, `engines/qfn/third_party/ggml/ggml-common.h` +
`ggml-common-tq.h`, both VERSION.txt-pinned) and serve 34 includes with no library (REPORT 1.4). The `ggml_type`
enum and its constants ride along in `ggml.h` - 71 files include it, most for the enum/sizes, a known minority
for the library calls.

**Recommendation:** yes - keep the vendored layouts AND the enum/type-constant header in-tree permanently (the
format contract is not the dependency); replace only the library (the dots, the MMQ instances, the Metal backend,
mtmd). Step 1's native type-traits header should carry the enum so no file needs the pin's `ggml.h` at all.

## Q2 - The parity oracle after the pin goes

The bitwise gates (REPORT 3.2) compare against the pin's own arithmetic: `rows_match_ggml` (ggml-cpu's dots),
the MMQ tab tests (the gathered MMQ), the dequant transcriptions (`dequantize_row_*`). `SAGUARO_ORACLE_SOURCE_DIR`/
`SAGUARO_ORACLE_BUILD_DIR` exist for exactly this ("Pinned llama.cpp source for independent CUDA parity tests",
engines/qfn/CMakeLists.txt:1033-1034) but their cache paths stay unset and "enabling them builds nothing"
(:1035-1036, the oracle targets were pruned with bench/micro).

**Recommendation:** freeze ONE oracle artifact - a build of the pinned commit's ggml-cpu + the MMQ instances we
replace, versioned as a test fixture (the pinned tarball is already cached in CI, windows.yml:58-72) - and wire
the bitwise gates to it through the existing oracle cache paths. KL goldens (`tools/qfn/kl.py`'s frozen
`kl-set.json` + reference dirs) cover the rounding-changing class without an oracle. Without this, every step's
"bitwise where exact" clause loses its reference the moment the pin is removed.

## Q3 - The aarch64/NEON lane: native rows or a vendored ggml-cpu slice?

The CPU lane's only x86-complete part is the native rows; aarch64 (DGX Spark / Grace) runs "ggml-cpu's own NEON
dot products for the native packs" (CMakeLists.txt:74-75, REPORT 2.B gap (a)). Native NEON rows for the ~10 types
in use are real new SIMD code (step 2's bulk, 20-40 h); a vendored slice of ggml-cpu's four quants files (the
NEON dots) is a much smaller copy with the same MIT license question the pin already answers.

**Recommendation:** keep a minimal vendored ggml-cpu slice (the NEON dot files + their block structs) for the ARM
lane until aarch64 is a first-class target with card time; write native NEON rows only if/when the ARM lane's
speed becomes a bar of its own. This keeps step 2's estimate at the low end and the portable-release story intact.

## Q4 - mtmd: which tower first?

Four towers ride the pin's mtmd: `glm5next` (GLM-5.3-Flash's vision-glm), `qwen2vl` + `qwen3vl` (Qwen4/Q3.6 VL,
the strata-vision path with the no-pad clip.cpp copy), `inkling2v` (Inkling-2). The native precedent exists four
times over (DS4/MM3/HY4/Ling towers, REPORT 2.E). The towers are patched into mtmd at setup
(`saguaro.py:6165-6170`) - so they are ours already, in mtmd's file shapes.

**Recommendation:** `glm5next` first (the flagship GLM path; its tower code is the most custom - the SwiGLU clamp,
the positions - and the ds4/mm3 native towers are the closest template), then `qwen2vl`/`qwen3vl` together (the
shared shape + the no-pad preprocessor), `inkling2v` last (the smallest user base). The process ABI (SVE1 records,
generate.cpp:17204) is kept throughout, so serve/ never changes.

## Q5 - GLM Metal: native rewrite, fold into the QFN Metal engine, or keep the stopgap?

`maya_metal` is the whole GLM engine on pinned ggml + ggml-metal + 2 patches (REPORT 2.D). `engines/qfn/metal` is
the native-Metal precedent but serves QFN models (GGML_METAL OFF). Step 4 is the largest rewrite after MMQ
(60-120 h) and its shape depends on this answer: (a) a native GLM Metal engine in the QFN style, (b) GLM folded
into the QFN Metal engine (one engine, two model families), or (c) the stopgap kept as long as GLM-on-Metal is
supported - Ken's Q6 already keeps it in 1.4.

**Recommendation:** decide AFTER 1.4 ships, with user data in hand: if GLM-on-Metal stays a supported config,
(b) is the honest long-term shape (one Metal engine, the MSL kernel style, no ggml at all) and (a) is dead work;
if it is niche, (c) with a budgeted annual check beats any rewrite. Do not schedule (a) before this is answered.

## Q6 - MMQ strategy: extend the Strata-side copies or write a native MMQ?

The remainder on CUDA (REPORT 2.C gap): the K-quants (the `saguaro_kq` DSO), `q2_k q3_k q6_k iq1_s q5_0`, the TQ
types, the tile-config tables, the activation quantizer, the GLU patch. Two routes: (a) extend the existing
natives - `moe_mmq_tab.cuh` is ALREADY a Strata-side copy of the scheduler (fingerprint-gated,
engines/qfn/CMakeLists.txt:2776-2800), `moe_fused`/`moe_fused_iq`/`dp4a_mmq` cover growing type sets, `wmma_gemm`
covers RDNA; (b) write a native MMQ from scratch (a new scheduler + per-type instances + config tables).

**Recommendation:** (a) - own the tab copy (drop the fingerprint gate, the copy becomes ours), extend the fused
int8 path type by type (the sm75_mma/dp4a method: int32-exact dots, CPU-pinned arithmetic tests first), keep the
FP16 dequant fallback for any (type, arch) pair not yet native (as today, engines/qfn/CMakeLists.txt:2850-2852),
and re-home the GLU fusion as a native fused-product entry in the registry (step 0's seam). (b) re-creates what
the pin already does, at the pin's arithmetic - the opposite of the parity gates' point.

## Q7 - The Gyro trellis types (TQ2_T/TQK6/TQK7): fold into step 5 or drop?

The TQ types exist ONLY through the configure-time overlay on the pin (REPORT 1.2): the overlay adds them to
ggml.h/mmq.cuh the way IQ2_XS is handled, anchor-gated, fail-soft to the FP16 path. The agentionai fork's
numbers are copies of IQ2_XS's (the overlay's header, :3-8). On CPU the native trellis rows already exist and are
~2.3x faster than the fork's ggml-cpu (tq_avx2.cpp:10-12). When the pin goes, the overlay has no host.

**Recommendation:** fold the TQ MMQ instances into step 5's native MMQ work (route (a) above - they are IQ2_XS-
shaped, the same Q8_0_16 tile layout, so they ride the same instance machinery); until step 5 runs, the overlay
stays as-is (it is fail-soft and anchor-gated). If Gyro support is dead by then, drop the overlay with the pin -
the CPU rows and the FP16 path need nothing.

## Q8 - The llama-lib dev tools: rewrite or drop?

`tools/llm_logits_dump.cpp` and `engines/qfn/tools/qwen4_dmtp/dump_dmtp_taps.cpp` link the llama lib for
`llama_model_load_from_file` (REPORT 1.3); `strata-vision-gguf-test` links it for the meta comparison
(engines/qfn/tools/vision/CMakeLists.txt:191). They are diagnostics, not product paths.

**Recommendation:** drop or rewrite at the step that removes the pin - the native `strata-gguf` reader
(engines/qfn/src/artifact/gguf_reader.cpp) covers the metadata need; the logits/taps dumps can read through it +
the engine's own dequant. Do not spend step time on them before then; do not let them hold the pin.

## Q9 - gguf-py (the fixture tooling): freeze the fixtures or port the packer?

`engines/qfn/tools/iq_fixture.py`/`iq_pack.py` import gguf-py from `third_party/llama.cpp` (via
`tools/_paths.py:15-16`) - the install-time zip's third purpose (setup.py:774: "gguf-py for the tools").
`qfn_gguf_reader.py` is already pin-free ("no ggml, no gguf-py", :1-8) and exists because the PyPI gguf package
cannot even name type 42 (Q2_0).

**Recommendation:** freeze the fixtures as data (the GGUFs they produce become testdata, regenerated rarely by a
dev with the pin present) and port the packer only if a fixture ever must be regenerated in-tree. This removes
setup.py's gguf-py download with the rest of the pin without touching any test's input.

## Q10 - Timing against 1.4: confirm the pieces are post-1.4 and the order vs the other 1.4 jobs

The only 1.4-critical part of this job is step 0 (the registry seam, inside PLAN-migration P6's existing 55-94 h,
ref/PLAN-migration.md:253). The pieces (steps 1-5, 210-420 h) are Ken's "after 1.4" (Q6). 1.4's own critical path
carries MU-1..MU-5 (the regrow fix, DECISIONS Q4 - the Mac stays on v1.3.11 until 1.4.0) and the P1-P11 migration.

**Recommendation:** yes - schedule step 0 inside P6 (1.4.3) and the pieces after 1.4.0, in the report's order
(1 -> 2 -> 3 -> 4 -> 5), with step 4's shape gated on Q5's answer and step 5 last. No piece is on 1.4's critical
path; none should be pulled forward.