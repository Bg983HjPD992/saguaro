# QUESTIONS-nemochonk-flash - the real decisions Flash landing needs (r3, 12-19)

Written with PLAN-nemochonk.md r3 (brief PLAN-nemochonk-flash-plan.md). Everything else about Flash is settled by
binding decisions (Q10 revised: Flash lands with Nano; Q3 revised: N1 after P3; Q12 revised: Paul's Nano default;
Ken Q2/Q11: published files only; Ken Q5: int8 K/V + indexer keys; D-041: warn, never refuse) or by the files
themselves (section 3F read 26 GGUF headers). These five need Ken. Each carries a recommendation; answer inline or
in DECISIONS-ken-nemochonk.md as before.

## QF1 - mangonel's NVMe: which file moves to ZFS for the MXFP4-class layouts?

mangonel's NVMe has ~243 GB free (brief). Most Flash layouts fit as published: Q2_K+MTP+mmproj 203.4 GB,
Q3_K_XL+mmproj 198.6, IQ3_XXS (Xylolabs) 177.1 / (magnitudedev) 178.9, IQ2_XXS (Xylolabs) 122.2 /
(magnitudedev) 128.1, MXFP4_MOE+mmproj 235.2 (no MTP). Two do not: **ggml-org MXFP4+MTP+mmproj = 244.6 GB**
(1.6 GB over) and **magnitudedev MXFP4+mmproj = 258.3 GB** (15.3 GB over). The MXFP4 layout is the quality anchor
(Xylolabs' published KL for the identical layout: 0.00255 / 98.20 %, the best of any file).

Candidates to move (brief): Qwen3.8-Flash-Next-Q8_0 (177 GB), GLM-5.3-Flash-Maya-L-IQ3_S (147 GB).

**Recommendation:** move **GLM-5.3-Flash-Maya-L-IQ3_S (147 GB)** to ZFS -> ~390 GB free -> ggml-org
MXFP4+MTP+mmproj (244.6) plus a second layout for the G3 rows (e.g. magnitudedev IQ2_XXS, 128.1) both fit with
headroom. GLM-5.3 is not in any BENCHMARKS.md production line; Qwen3.8-Flash-Next-Q8_0 **is** mangonel's production
profile (BENCHMARKS:27) and should stay on the fast tier. If Ken would rather not move anything: ship Flash on
mangonel with the <=203.4 GB set (Q2_K+MTP becomes the MXFP4-class stand-in - same traffic, 19.9 vs 20.3 GB a
token) and revisit when disk frees up. No action taken here; this is the question, not the move.

## QF2 - which layouts get mangonel's Flash G3 rows (the default pick)?

The per-host default rule (Ken Q2) needs G3 runs on our engine. Flash's card round is mangonel-only (~12-20 h,
section 7G), so the candidate set is worth one decision. Traffic spans 13.2-34.8 GB a token; published quality
spans KL 0.00255 (MXFP4) to 1.13 (IQ1_S), with magnitudedev's own-method numbers not comparable (NR14).

**Recommendation:** three candidates, one row each in F-G2:
1. **ggml-org MXFP4 + MTP + mmproj** (244.6 GB; quality anchor; needs QF1) - or **Q2_K + MTP + mmproj** (203.4 GB,
   fits today) if QF1 says no;
2. **Xylolabs Q3_K_XL + ggml-org mmproj** (198.6 GB; mid quality KL 0.0706; fits today);
3. **magnitudedev IQ2_XXS + mmproj** (128.1 GB; the traffic floor at 13.2 GB a token; MTP embedded; fits today).
The fastest that passes F-G1's KL bar becomes mangonel's Flash default; the other two become the documented
alternatives. IQ1_S/IQ1_M/IQ2_XS/IQ3_XXS/MXFP4_MOE/mag IQ3_XXS/mag MXFP4 stay importable-as-published without G3
rows (their hosts are stream-only anyway, QF3).

## QF3 - Flash on the stream-only hosts: offer, or hold?

Flash fits nowhere except mangonel (6F): mortar's one marginal row is Xylolabs IQ1_S (93.6 GB against ~100 GB
combined capacity, +9 GB state makes it marginal), everything else streams from SSD; Paul (~39 GB combined) and
the Mac (24.5) stream everything. The brief scopes the card round to mangonel, so those hosts' rows would be
ESTIMATEs until a user runs G3.

**Recommendation:** **offer Flash on every host** (Q10 revised: "folks can go either way at their discretion"),
with the D-041 pattern from Paul's Nano row: loads with a loud warning ("runs from SSD with an expert cache;
ESTIMATE X tok/s; not a production default"), never refused, never a host default. mortar/Paul/Mac get no dedicated
Flash card time; if a user later wants measured rows there, that is a new card-budget request. The alternative -
hold Flash to mangonel until stream rows are measured - contradicts "go either way" and adds a gate nobody asked
for.

## QF4 - magnitudedev's files: support as published, or land ggml-org + Xylolabs first?

magnitudedev's GGUFs sit outside the ggml-org pattern: IQ4_NL attention (GDP blocks), Q6_K dense/shared/latent,
BF16 embedding/router/indexer/DSA-attn, a small BF16 `output.weight` (46.1 M elements, [8192, 5632]-shaped) whose
role no card explains, MTP embedded in all three mains **and** a separate 6.5 GB MTP file whose pairing is
unexplained, and no LICENSE.md in the repo (licence by provenance, section 2). Its IQ2_XXS is the traffic floor
(13.2 GB a token) and its IQ3_XXS the best of its own ladder - worth having.

**Recommendation:** **support as published** (Ken Q2/Q11: support upstream or community quants as offered), gated
on F2's loader test: every tensor of every mag file identified - including the small `output.weight` - before its
files ship. If the tensor is still unidentified at landing time, the mag files offer with a warning (D-041), never
refused. Deferring mag entirely would drop the traffic-floor layout from the G3 set (QF2 candidate 3) for no
safety gain: the files are data under Mistral's licence either way, and the loader test is the same test Nano's
community quants already pass through.

## QF5 - what is Flash's G2 KL base?

Nano's G2 base is the release bytes (BF16 + MXFP4) run through llama.cpp on mangonel's CPU. Flash's release
(base repo consolidated safetensors, ~252 GB) packs its routed experts as MXFP4 already (params.json
`converted.PackMxfp4RoutedExperts`), so ggml-org's MXFP4 GGUF carries the same expert bytes - but its dense
weights are Q8_0, not the release's BF16.

Options:
(a) download the base repo's 252 GB, convert, run llama.cpp on it - the true release bytes; +252 GB of disk (folds
into QF1's budget) and conversion wall time on mangonel;
(b) use the **ggml-org MXFP4 GGUF as the base** - same MXFP4 expert bytes, no extra download, native load; the KL
base is very slightly "warmer" than the release (Q8_0 dense), but the bar is 1.5x the base-vs-base floor, which is
computed on the same base, so the rule is unaffected.

**Recommendation: (b)** - the ggml-org MXFP4 GGUF as the F-G0/F-G1 base (it is also QF1's flagship layout and
F-G2 candidate 1, so the reference run doubles as the fixture source). Disclose the dense-precision difference in
the G2 row. If Ken wants release-byte purity, (a) rides with QF1's disk decision.