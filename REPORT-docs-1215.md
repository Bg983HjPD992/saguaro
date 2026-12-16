# REPORT-docs-1215

The run's report for PLAN-docs-1215 (docs-1215: record the 12-15 card results in the docs). Force-added past the shared info/exclude that names it, the house way; the PLAN file and ref/ stay untracked.

## §1 What changed

docs/SETTINGS.md now carries the 12-15 card batch's measured effect per card for the six switches PLAN-docs-1215 names, plus the DeepSeek 1214 drafter note. Measured claims only, no names; docs only, no code. One commit, 4fcdf25e94, docs/SETTINGS.md +9/-2.

- `SAGUARO_SM61_EXPERT_GRP` (P40): the re-measurement appended to the existing row - GRP as the sm_61 default +5.5..10 % solo and +5 % at 2/4 chats on UD-Q4_K_XL, +12 % / +9 % / +10 % on UD-Q6_K, reads flat; +4..+5 % on top of the table in the first run. The GPU parity test's PASS (relative L1 7e-8..1.1e-7, the summation order only) and the KL 0.0515 / top-1 94.6 % (kl.py's bar says FAIL - the summation order's few flipped q8_1 codes compounded over 41 layers). The verdict: GRP becomes the sm_61 default. The row's "until our P40 re-measurement" now reads "follows".
- `SAGUARO_SM75_EXPERT_MMA` (4x T4): the measurement appended to the existing row - solo -13.4 %, 2 chats -16.6 %, 4 chats -10.6 %, the 8.8K read ~-1.5 % (base-vs-base spread <1.5 %). Slower, stays off.
- `SAGUARO_WMMA_GEMM` (RX 9070 XT): a new row after `SAGUARO_GEMM_AUTOTUNE` - the 128x256 large-tile kernel -70 % on the 8K read (rocprofv3: VGPR 256 + 956 B/lane of scratch, 150 launches 7.54 s against hipBLASLt's MT128x128x32_MI16x16x1's 0.318 s, a 16K read 3.23 -> 11.06 s), off the path; `SAGUARO_WMMA_GFX12_128`'s 128x128 successor -49 % against WMMA_GEMM's own tiles' -22 %. Stays opt-in (off). RDNA3 unmeasured.
- `SAGUARO_RDNA_MALL` (RX 9070 XT): a new section in the Qwen4 part - the MALL residency policy, load hints only; neutral (106.5 / 126.9 / 5032 against the base's 105.1 / 127.4 / 5072 and a second base's 103.1 / 128.2 / 5053, inside the ~2 % spread), bit-identical. Stays opt-in (off).
- `SAGUARO_HC_FUSE` (RX 9070 XT, 4x T4): a new entry in the Qwen4 part - neutral on both. The branch that carries it was not merged: its merge halved the T4's solo decode even with the switch off (40 vs 78 tok/s per answer, the same drafts accepted); `hc-fuse-solo-regress` is queued.
- DeepSeek 1214 drafter note (4x T4): in the 4.3 GB drafter section - xs2 at `DRAFT_VRAM=32` +59 % / +26 % / -5 % against no drafter (acceptance 80-95 %, the drafter 1502 MB); the Q8_0 drafter -2..-10 % (its 6.3 GB evicts ~400 experts per card set). xs2 at `DRAFT_VRAM=32` is the 1214 drafter for 1-2 chats, the candidate for the 1214 config default.

## §2 Files

- docs/SETTINGS.md (the only file changed; +9/-2).

## §3 Tests run

- tools/test_settings_doc.py (CPU-only): 5 tests OK.

## §4 Open questions

- The switches' code is on the unmerged card-1215 branches (saguaro/q1-wmma-gfx12-fix, saguaro/q1-rdna-mall-residency, saguaro/q1-hc-fuse-solo-regress, saguaro/q1-card-1215b). The rows for `SAGUARO_RDNA_MALL`, `SAGUARO_HC_FUSE` and `SAGUARO_WMMA_GFX12_128` document switches not in this tree; when those branches merge the rows should be re-checked for consistency.
- `SAGUARO_SM61_EXPERT_GRP`'s "Default" column still reads "off" (this tree's code); the verdict is that GRP becomes the sm_61 default (the sm61-grp-default branch, queued for int-1310e). When that branch merges the column should be updated.
- The WMMA_GEMM row's RDNA3 (gfx1100 / gfx1151) figure is "unmeasured".
- The HC_FUSE merge regression (the T4 solo decode halved even with the switch off) is not yet explained; `hc-fuse-solo-regress` is queued.

## §5 GPU owed to the manager

None run here (the plan is docs only, no GPU). The measurements above are the 12-15 card batch's (ref/CARD-BATCHES.md). Owed to the manager, if any:
- the RDNA3 (gfx1100 / gfx1151) WMMA_GEMM card A/B (the row's "unmeasured").
- the HC_FUSE merge-regression bisect (`hc-fuse-solo-regress`).
- the sm61-grp-default P40 load (default vs `=0`) to confirm the table row takes, when that branch lands.

## §6 Run record

Force-added past the shared info/exclude that names REPORT-docs-1215.md, the house way; the PLAN file and ref/ stay untracked. No GPU, no engine, no nvidia-smi; no sub-agents; no questions asked; relative paths only, no cd, no git stash, no git add -A; scratch/ stays out; named-path commit; no attribution lines.