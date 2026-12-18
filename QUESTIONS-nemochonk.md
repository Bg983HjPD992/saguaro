# QUESTIONS-nemochonk - Ken's decisions for the Mistral 5 Nano port (PLAN-nemochonk.md)

Each question has a recommendation. Q1-Q3 are the ones that change the plan's shape; the rest have a default the
plan already follows unless Ken says otherwise. Section numbers refer to PLAN-nemochonk.md.

## Top three

**Q1. Maya's engine licence: accept its attribution, or build only from MIT sources? (section 2)**
- **The facts.** Maya's NemoChonk engine (src/nemochonk, tests/nemochonk, tools/nemochonk, cmake/nemochonk.cmake) is
  under the Project Maya Attribution License 1.0, since its first release v1.2.23. That is MIT plus a notice we must
  display:
  - "Mistral 5 Nano engine by Peasant Smith / Project Maya - https://github.com/mw00/project-maya";
  - in our README's first section, in the UI wherever Saguaro describes its engines (engine / model info page,
    `--version`, `--help`), and in the release notes of the release that first adds, or substantially changes, the
    ported parts;
  - no implying we wrote those parts, no Maya / Peasant Smith names to promote us;
  - rights end automatically on a breach (30-day cure).
  - "A port or translation" counts as a derived work, so reading Maya's kernels and re-typing them also triggers it.
  - It would be Saguaro's first attribution-licensed import: our Qwen4 runs on QFN, not on maya-qwen4moe.
- **(a) Accept.**
  - Port Maya's GDP, MQA-256, latent-MoE and wide-residual kernels where they beat ours. Our runtime does the
    rest: conversations, sampler, scheduling, placement.
  - Add the notice in the four places, a LICENSES.md table for models/nemochonk, and a lint that keeps the notice
    present.
- **(b) Clean room.**
  - The implementer never reads src/nemochonk. Build from our DS4/QFN kernels + llama.cpp, Basalt, Strata #10138
    and PolyStrata #872 (all MIT).
  - It costs ~10-15 extra agent-hours and probably some speed on RDNA3/4, where Maya's WMMA kernels are the most
    tuned.
- **Recommendation: (a).** It is one line in four places, Maya is already our credited upstream (NOTICE.md), and
  speed comes first. Most of the kernels we need are ours anyway (DS4 MXFP4 / indexer / CPU lane, QFN GDN), so the
  Maya share stays small and well-bounded.

**Q2. Evaluate the model before the port? (section 7, N2)**
- **The job.** Build Maya's maya-nemochonk v1.2.29 unmodified in a scratch dir (never deployed, test protocol, own
  port, CLAIM line). Run Maya-L on mangonel's 4 T4s and Maya-M on mortar for ~3 h of card time.
- **What it measures.**
  - time-to-correct-answer on our agent tasks, thinking on, against production Qwen4;
  - solo decode and read speed;
  - behaviour at 100K+.
  - It cannot test several conversations: Maya's engine answers one request at a time.
- **Why.** The model card's AA indices put Nano well above Qwen4-35B-A3B (35.7 vs 24.7) and above Qwen3.8-Flash-Next
  (28.2). If that holds on our tasks, Mistral 5 is a production-default candidate and the port moves up 1.4's order.
  If not, it is a supported family at normal priority.
- **Recommendation: yes, now.** S job, 1-2 h + ~3 h of cards in a quiet window. It decides the port's priority before
  ~95 agent-hours go in.

**Q3. Default quant per host, and the "MXFP4 experts + Q8_0 dense" mix (sections 3, 6; Q12 holds the detail)**
- **The facts.**
  - The released dense projections are BF16 and make up 90 % of a token's weight traffic (8.4 of 9.3 GB).
  - Maya-M/S (IQ experts + Q8_0 dense) beat lossless Maya-L on decode on every V100 and RDNA3 row Maya published,
    because of the dense Q8_0.
  - A mix that keeps the release's exact MXFP4 experts and stores the dense part as Q8_0 (setup converts locally;
    nothing redistributed) reads 5.4 GB a token, close to Maya-M's 5.2 GB.
- **Recommendation.**
  - mangonel: the mix as the default if its KL vs Maya-L is at or below 0.005 (Maya-M is 0.0197) and G3 shows
    >= +25 % decode; else Maya-L. All experts fit on the 4 T4s either way.
  - mortar: Maya-M vs the mix by A/B; Maya-L offered.
  - Paul: Maya-S at <= 256K, supported, not his production default.
  - The Mac: deferred (Q15).

## The rest

**Q4. When does the work start? (section 7)**
- Recommendation: start N0 now: kernels + model math as libraries with CPU parity tests. It has no runtime
  dependency and can use free agent slots beside P3/P4 without touching the critical path.
- N1 (the family on the Model interface) after P5. It ships as its own 1.4.x release beside the P7 engine ports.
  Nobody depends on it yet, so it does not block them.

**Q5. A stopgap for users before P5 (Maya's engine behind the LegacyDriver)?**
- **Recommendation: no.**
  - It would be single-conversation, and scalar on mangonel's AVX1 CPU lane.
  - It does not build for the P40.
  - It is deleted at P7's end (the LegacyDriver goes).
  - It doubles the integration work.
- Q2's evaluation covers "can we use it at all" without shipping it.

**Q6. K/V format (section 3)**
- Recommendation: int8 K/V and int8 indexer keys at every context (our no-K/V-compression rule). That gives 6.23 GB a
  conversation at 1M, 1.25 GB of it on the card.
- The MTP layer's K/V is int8 too: drafts are verified exactly, so it affects acceptance only.
- Maya's default is F16 (12.1 GB at 1M); Basalt offers nvfp4. Neither is taken.

**Q7. FP8 (section 5)**
- The release's "FP8 projections" are BF16 tensors with unused F32 scale side tensors (llama.cpp drops them; Maya-L
  keeps the bytes and computes BF16). Mistral's vLLM rounds them to FP8 at serve time; Basalt matches that with MXFP8.
- Recommendation: BF16, as llama.cpp and Maya do: the release bytes, no extra rounding, and none of our cards except
  gfx1201 has FP8 matrix hardware.
- No FP8-checkpoint input in 1.4: setup would convert such a checkpoint to BF16 / Q8_0 if it ever matters.

**Q8. Where the indexer keys and K/V rows live (sections 4, 6)**
- Recommendation: the indexer keys in VRAM (every step scores all of them). The main K/V rows may sit in the host tier
  past a VRAM window: a decode step reads only the 2,048 picked rows a layer, 8.6 MB a token over PCIe.
- This is Maya #1853's idea (32K in VRAM, the rest host-mapped). On mangonel it is what keeps all experts on the
  cards at 4 x 1M.

**Q9. Which GGUFs we read and offer (section 1)**
- Recommendation: the loader reads both name schemes, Maya's original names and llama.cpp's `blk.N`. The bytes are
  identical, and each map is ~50 lines.
- Setup offers Maya's Maya-L / Maya-M / Maya-S + the vision file, and recognises ggml-org's MXFP4 / IQ2_M and other
  llama.cpp-named quants (types: MXFP4, BF16, Q8_0, IQ3_S, IQ2_M; K-quants via the existing kernels) for
  `--import-model`.
- No Saguaro-published quants in 1.4. The licence would allow them with the notice, but they are not needed.

**Q10. Correctness reference (section 7)**
- Recommendation: llama.cpp at 3ea58b12 (merged #35028 + #35052; MIT; BF16 + MXFP4 = the release bytes) as the G2
  base on our own cards, at 2K / 32K / 120K. Maya's engine as the second opinion.
- Needle retrieval at 250K and 1M beyond 128K: llama.cpp itself verified only to 128K.
- Mistral's vLLM fork does not run on our cards (Hopper/Blackwell FP8 kernels). Basalt's published comparison with it
  (KLD 0.006, top-1 97.3 %) is context, not a gate.

**Q11. Mistral 5 Flash (422B-A24B) (section 9)**
- Recommendation: not in 1.4. Only mangonel can hold it (~248 GB against ~243 GB of RAM capacity + 58.7 GiB of
  VRAM), at an estimated 5-8 tok/s.
- The family code covers its geometry. Revisit when a ~2-bit Flash quant exists and Ken wants it on mangonel.

**Q12. Accept the Q8_0-dense mix as a Saguaro-made quant? (sections 3, 6)**
- It is made locally by setup from Maya-L (dense BF16 -> Q8_0, minutes, no download), never published.
- Recommendation: yes, with the gate in Q3: KL vs Maya-L measured and <= 0.005, G3 >= +25 % decode.
- Maya-L stays offered and labelled exact. The mix is not Turbo/lossy-mode material: it is a quant choice, like
  Maya-M.

**Q13. Paul (section 6)**
- Recommendation: setup offers Maya-S on Paul.
  - At 256K it fits within our ~18 GiB RAM share with ~52 % of the experts on the P40.
  - 1M loads with the over-allocation warning and red bar (Ken 12-16).
  - Maya-M and Maya-L load with a loud warning (page cache / SSD); never refused (support-everyone-viable).
- Not Paul's production default. Card tests on the P40 only, under his idle rules.

**Q14. Features not taken from Maya**
- Recommendation: skip in 1.4:
  - refusal ablation (Maya's opt-in "refusal direction");
  - SYCL (D-016);
  - Maya's own placement, UMA and mixed-GPU planners (our exec::Plan);
  - Turbo: there are no lossy features; Caps.turbo is empty, so no button.
- Revisit ablation only if asked.

**Q15. The Mac (section 6)**
- Recommendation: schedule NemoChonk's Metal kernels with metal-unify (Ken 12-18: Metal as a gpu:: backend in the
  same build), as part of that work (~19-25 h), not before. Maya has no Metal path; llama.cpp's Metal MXFP4 kernels
  (MIT) are the reference.
- On 32 GB only Maya-S runs, with ~11.5 GiB of experts streamed from the SSD: an estimated 5-10 tok/s. Supported with
  a warning, never a Mac default.

**Q16. Upstream cadence (section 8)**
- Maya shipped 7 releases in 12 hours on 12-18.
- Recommendation: pin v1.2.29 now, for reading and for the Q2 evaluation. Re-pin once when N0.3 starts, to the newest
  tag that has stood >= 48 h with no NemoChonk fix after it. Sync once more before the N1 gate.
- Exact changes as they are, KL-check inexact ones. Never daily.
