# Ken's answers to QUESTIONS-nemochonk.md (12-18)

## Q1 - no evaluation run (Ken 12-18): "we don't need a card test for other people's engine, thats just a waste of our time"
- No pre-port card time on llama.cpp, Basalt or anything else. The port's priority is set by the plan, not an eval.
- llama.cpp stays the CPU/correctness reference for G2 (KL) where the plan needs one; speed is judged on our own engine.

## Q2 + Q11 - no Saguaro-made quants (Ken 12-18): "i'm not sure i want to be in the business of maintaining/providing
## quants, we can adjust as needed, but the goal it to support either upstream or community quants as offered"
- Drop the locally made "MXFP4 experts + Q8_0 dense" mix (Q11 = no). Setup offers only published GGUFs: upstream
  (ggml-org MXFP4+BF16, IQ2_M, mmproj) and community quants as offered on HF, read as published.
- Per-host default = the fastest published file that fits and passes the KL bar, chosen from the G3 runs on our engine
  (mangonel/mortar: MXFP4+BF16 vs the community Q8-dense quants; Paul: IQ2_M <= 256K). The decision can be revisited
  later ("we can adjust as needed").

## Q3 - start N0 now on spare slots; N1 after P5 (Ken 12-18). Q4 - no stopgap (follows: N0 now, no llama-server profile asked for).

## Q5 - int8 K/V and int8 indexer keys at every context, MTP K/V int8 too; no F16, no nvfp4 (Ken 12-18)

## Q6 - BF16 as the release ships it, no FP8 rounding, no FP8-checkpoint input in 1.4 (Ken 12-18). Later enhancement: use FP8/newer matrix hardware (9070 XT gfx12 FP8 WMMA, sm_89+/sm_90+ FP8) where it pays - on the after-1.4 list.

## Q8 - loader reads both name schemes (llama.cpp blk.N + release safetensors names); setup primary = ggml-org MXFP4, IQ2_M, mmproj; community GGUFs importable as published under neutral layout names and eligible for per-host defaults; no own mix, no own IQ3_S+Q8, no own converter (Ken 12-18)

## Q7 - indexer keys in VRAM; main K/V rows past a VRAM window in the host tier, decode reads the 2,048 picked rows a layer (Ken 12-18)

## Q9 - correctness reference = llama.cpp 3ea58b12 on mangonel CPU (no card time), BF16+MXFP4 release bytes, 2K/32K/120K KL base; needle checks at 250K and 1M past 128K; Basalt/vLLM numbers context only (Ken 12-18)

## Q10 - Mistral 5 Flash not in 1.4.0; planned for a later 1.4.x bump (same family code, larger geometry) once a fitting quant exists (Ken 12-18)

## Q12 - Paul: setup offers ggml-org IQ2_M (fits 256K in ~18 GiB, ~52% experts on the P40; 1M loads with the over-allocation warning/red bar); IQ3_S+Q8 and MXFP4+BF16 load with a loud warning, never refused; not his production default; P40 card tests under his idle rules (Ken 12-18)

## Q13 - skip ablation/steering, SYCL, a family-only planner and Turbo for now; revisit when a lossy Turbo mode exists for this model (Ken expects within ~2 weeks) (Ken 12-18)

## Q14 - Mac: NemoChonk Metal kernels inside the metal-unify work (~19-25 h), not before; llama.cpp Metal (MIT) the reference; 32 GB = IQ2_M only, supported with a warning, never the Mac default (Ken 12-18)

## Q15 - upstream cadence as described: llama.cpp 3ea58b12 as the read/compare reference (not built in), one re-pin before G2; Basalt v0.9.0 then its next tag at N1.1; Strata #10138 / PolyStrata #872 when merged or at N0.11; no Maya pin; exact as-is, inexact KL-checked, never daily (Ken 12-18)
