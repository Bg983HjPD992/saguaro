# QUESTIONS-nemochonk - Ken's decisions for the Mistral 5 Nano port (PLAN-nemochonk.md)

Each question has a recommendation. Q1-Q3 are the ones that change the plan's shape; the rest have a default the
plan already follows unless Ken says otherwise. Section numbers refer to PLAN-nemochonk.md.

Decided, so no longer asked: the licence (D-043, Ken 12-18). We do not accept the Project Maya Attribution License;
the port is built from MIT sources only (llama.cpp, Basalt, Strata, PolyStrata, our DS4/QFN, the model's own
params/weights), and Maya's attribution-licensed engine is never ported, copied or read.

## Top three

**Q1. Evaluate the model before the port, and against what? (section 7, N2)**
- **The job.** Run the model unmodified on our cards for ~3 h in a quiet window (scratch build, never deployed, own
  port, CLAIM line; on mangonel never touching llama-swap): MXFP4+BF16 on mangonel's 4 T4s, MXFP4+BF16 or IQ3_S+Q8 on
  mortar.
- **What it measures.** Time-to-correct-answer on our agent tasks, thinking on, against production Qwen4; solo and
  2-conversation decode and read speed; behaviour at 100K+.
- **Which engine.**
  - **llama.cpp at 3ea58b12** (MIT, merged, has MTP). It runs on every host we have: CUDA on the T4s and the P40
    (CUDA 12), HIP on mortar (mind #35129: keep ubatch <= 64 or check reasoning output), Metal on the Mac. It serves
    several requests (`--parallel`), so the 2-conversation row is real. It is also our G2 correctness base and the
    G3 speed baseline, so the evaluation numbers carry straight into the gates.
  - **Basalt v0.9.0** (MIT) is the stronger multi-request engine (64 requests, drafts in one chain, quality checked
    against vLLM), but it is built and tested on RTX 5080/5090: sm_75 is unverified and there is no HIP. A second
    baseline on mangonel only if it builds there in under an hour.
  - **An unmodified Maya engine run** would be a speed reference only (one request at a time, no P40 build). Running
    it is not porting it, but it adds nothing the public reports (#1838, #1844, the release notes) do not already
    give, and keeping a Maya build around invites the D-043 mistake (NR9). Skip it.
- **Why now.** The model card's AA indices put Nano well above Qwen4-35B-A3B (35.7 vs 24.7) and above Qwen3.8-Flash-Next
  (28.2). If that holds on our tasks, Mistral 5 is a production-default candidate and the port moves up 1.4's order.
  If not, it is a supported family at normal priority.
- **Recommendation: yes, now, on llama.cpp** (Basalt second on mangonel if it builds). S job, 1-2 h + ~3 h of cards.
  It decides the port's priority before ~108 agent-hours go in.

**Q2. Default layout per host, and our "MXFP4 experts + Q8_0 dense" mix (sections 3, 6; Q11 holds the detail)**
- **The facts.**
  - The released dense projections are BF16 and make up 90 % of a token's weight traffic (8.4 of 9.3 GB).
  - The public speed tables show the Q8-dense community quants (IQ3_S+Q8, IQ2_M) beating the lossless MXFP4 + BF16
    GGUF on decode on every V100 and RDNA3 row, because of the dense Q8_0.
  - A mix that keeps the release's exact MXFP4 experts and stores the dense part as Q8_0 (setup requantizes ggml-org's
    MXFP4 GGUF locally; nothing redistributed) reads 5.4 GB a token, close to IQ3_S+Q8's 5.2 GB.
- **Recommendation.**
  - mangonel: the mix as the default if its KL vs MXFP4+BF16 is at or below 0.005 (the community IQ3_S+Q8 is 0.0197)
    and G3 shows >= +25 % decode; else MXFP4+BF16. All experts fit on the 4 T4s either way.
  - mortar: the mix vs IQ3_S+Q8 by A/B; MXFP4+BF16 offered.
  - Paul: IQ2_M (ggml-org's) at <= 256K, supported, not his production default.
  - The Mac: deferred (Q14).

**Q3. When does the work start? (section 7)**
- Recommendation: start N0 now: kernels + model math as libraries with CPU parity tests (53-97 h, ~68). It has no
  runtime dependency and can use free agent slots beside P3/P4 without touching the critical path.
- N1 (the family on the Model interface, 30-64 h, ~40) after P5. It ships as its own 1.4.x release beside the P7
  engine ports. Nobody depends on it yet, so it does not block them.

## The rest

**Q4. A stopgap for users before N1 ships?**
- The only MIT stopgap is llama.cpp itself (a llama-server profile). Saguaro's LegacyDriver would add nothing: it
  goes at P7's end.
- **Recommendation: no Saguaro stopgap.** If Ken wants the model usable sooner after Q1, a llama.cpp llama-server
  profile on mangonel (Ken's call, set up at an idle moment by the normal install rules) is the cheap route; it is
  single-host, no Saguaro features.

**Q5. K/V format (section 3)**
- Recommendation: int8 K/V and int8 indexer keys at every context (our no-K/V-compression rule). That gives 6.23 GB a
  conversation at 1M, 1.25 GB of it on the card.
- The MTP layer's K/V is int8 too: drafts are verified exactly, so it affects acceptance only.
- F16 (12.1 GB at 1M) and Basalt's nvfp4 are not taken.

**Q6. FP8 (section 5)**
- The release's "FP8 projections" are BF16 tensors with unused F32 scale side tensors (llama.cpp drops them). Mistral's
  vLLM rounds them to FP8 at serve time; Basalt matches that with MXFP8.
- Recommendation: BF16, as llama.cpp does: the release bytes, no extra rounding, and none of our cards except gfx1201
  has FP8 matrix hardware.
- No FP8-checkpoint input in 1.4: setup would convert such a checkpoint to BF16 / Q8_0 if it ever matters.

**Q7. Where the indexer keys and K/V rows live (sections 4, 6)**
- Recommendation: the indexer keys in VRAM (every step scores all of them). The main K/V rows may sit in the host tier
  past a VRAM window: a decode step reads only the 2,048 picked rows a layer, 8.6 MB a token over PCIe.
- On mangonel this is what keeps all experts on the cards at 4 x 1M.

**Q8. Which GGUFs we read and offer (sections 1, 2)**
- **Licence of the community files.** The peasantsmith "Maya-L / Maya-M / Maya-S" GGUFs on HF are quants of
  Mistral's weights under Mistral's licence (`general.license` and the repo LICENSE.md are Mistral's), with no engine
  code in them. Using them is using Mistral's weights as data; D-043 is about Maya's engine code.
- Recommendation:
  - The loader reads both name schemes: llama.cpp's `blk.N` (from llama.cpp conversion/nemochonk.py, MIT) and the
    release's original safetensors names (from the release itself). The bytes are identical; each map is ~50 lines.
  - Setup's primary downloads are ggml-org's MXFP4 GGUF, IQ2_M and mmproj; our mix is a local requantize of the
    MXFP4 GGUF. The community GGUFs are importable as "community GGUFs on HF" under neutral layout names
    (MXFP4+BF16, IQ3_S+Q8, IQ2_M), not offered by default.
  - An IQ3_S+Q8 file of our own (requantize with an imatrix) only if the Q2 A/B picks that layout for mortar and no
    ggml-org file of that type exists (~1 S job).
  - No own safetensors converter: llama.cpp's covers that path.
  - No Saguaro-published quants in 1.4. The licence would allow them with the notice, but they are not needed.

**Q9. Correctness reference (section 7)**
- Recommendation: llama.cpp at 3ea58b12 (merged #35028 + #35052; MIT; BF16 + MXFP4 = the release bytes) as the G2
  base on our own cards, at 2K / 32K / 120K. No second engine opinion is needed; Basalt's if it builds.
- Needle retrieval at 250K and 1M beyond 128K: llama.cpp itself verified only to 128K.
- Mistral's vLLM fork does not run on our cards (Hopper/Blackwell FP8 kernels). Basalt's published comparison with it
  (KLD 0.006, top-1 97.3 %) is context, not a gate.

**Q10. Mistral 5 Flash (422B-A24B) (section 9)**
- Recommendation: not in 1.4. Only mangonel can hold it (~248 GB against ~243 GB of RAM capacity + 58.7 GiB of
  VRAM), at an estimated 5-8 tok/s.
- The family code covers its geometry. Revisit when a ~2-bit Flash quant exists and Ken wants it on mangonel.

**Q11. Accept the Q8_0-dense mix as a Saguaro-made quant? (sections 3, 6)**
- It is made locally by setup from ggml-org's MXFP4 GGUF (dense BF16 -> Q8_0, minutes, no extra download), never
  published.
- Recommendation: yes, with the gate in Q2: KL vs MXFP4+BF16 measured and <= 0.005, G3 >= +25 % decode.
- MXFP4+BF16 stays offered and labelled exact. The mix is not Turbo/lossy-mode material: it is a quant choice, like
  IQ3_S+Q8.

**Q12. Paul (section 6)**
- Recommendation: setup offers IQ2_M (ggml-org) on Paul.
  - At 256K it fits within our ~18 GiB RAM share with ~52 % of the experts on the P40.
  - 1M loads with the over-allocation warning and red bar (Ken 12-16).
  - IQ3_S+Q8 and MXFP4+BF16 load with a loud warning (page cache / SSD); never refused (support-everyone-viable).
- Not Paul's production default. Card tests on the P40 only, under his idle rules.

**Q13. Features not in 1.4**
- Recommendation: skip:
  - refusal ablation / steering;
  - SYCL (D-016);
  - any per-family placement, UMA or mixed-GPU planner (our exec::Plan covers it);
  - Turbo: there are no lossy features; Caps.turbo is empty, so no button.
- Revisit ablation only if asked.

**Q14. The Mac (section 6)**
- Recommendation: schedule NemoChonk's Metal kernels with metal-unify (Ken 12-18: Metal as a gpu:: backend in the
  same build), as part of that work (~19-25 h), not before. llama.cpp's Metal kernels (MIT; Nano runs at 25-28 tok/s
  on an M3 Max) are the reference.
- On 32 GB only IQ2_M runs, with ~10 GiB of experts streamed from the SSD: an estimated 5-10 tok/s. Supported with a
  warning, never a Mac default.

**Q15. Upstream cadence (section 8)**
- Recommendation: llama.cpp pinned at 3ea58b12 now (fixtures, Q1, G2). Re-pin once before the G2 gate, to the newest
  commit with no NemoChonk fix in the 48 h after it; fixtures and base move together. Basalt read at v0.9.0, re-read
  at its next tag when N1.1 starts. Strata #10138 / PolyStrata #872 read when merged or at N0.11.
- No Maya pin: nothing is taken from its engine.
- Exact changes as they are, KL-check inexact ones. Never daily.
