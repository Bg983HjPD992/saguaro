# NemoChonk - Mistral 5 Nano and Flash

**NemoChonk** is Mistral 5's mixture-of-experts family in two sizes, one family on one engine:

- **Nano** - **[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview):**
  95.2 B parameters, 6.7 B active a token. A big server holds it whole; one strong card runs it with the experts the
  card does not hold computed from RAM.
- **Flash** - **[NemoChonk-Flash-422B-A24B-Preview](https://huggingface.co/mistralai/NemoChonk-Flash-422B-A24B-Preview):**
  422 B parameters, 24 B active a token. Only a big server holds it (its experts alone are 215.6 GB); smaller PCs run
  it from the SSD, with a warning.

The setup offers **Nano** now - pick NemoChonk in the model list, or
`./saguaro.sh --setup --model nemochonk` (the menu asks the pack; `--model nemochonk-nano` picks the geometry
directly).  **Flash is not offered in this release:** no measured run of it on Saguaro's engine yet - its files stay
pinned in the catalog, and `--model nemochonk-flash` says so and stops.  Speed tuning continues through the 1.4.x
releases.  Nano is text only in this release - the model host serves no pictures - and has a 1 M context.

Back to [the models](../MODELS.md) and the [README](../README.md).

## What it is

**Nano** is 40 blocks of three kinds of layer: 32 GDP mixers (a gated delta product - a recurrent state, not
attention, and no RoPE), 8 DSA sparse-attention mixers (a lightning indexer picks the top 2,048 keys a token), and 28
latent MoE FFNs (512 MXFP4 experts in a 768-wide latent, top-10 of them, beside a BF16 shared expert), plus 4 dense
FFNs. A 262K Tekken vocabulary, a 1-layer MTP head (depth 3) that drafts, and the Pixtral vision tower.

**Flash** is the same design at 92 sublayers - 40 GDP, 12 DSA, 36 MoE, 4 dense - at a wider geometry. The engine reads
each file's geometry from the file itself; the two sizes are one family plug-in.

No RoPE and a recurrent mixer mean the 1 M context is native: there is no scaling switch to turn, and the K/V is
cheap (below).

## The licence, and the notice at download

The weights are under Mistral's **Mistral 5 Ecosystem Open-Weight** licence (a "modified MIT"): use, copy, modify,
distribute, sublicense, sell, fine-tune and make derivatives are permitted, keeping the notice ("Attribution notice:
2026 - Mistral" and the permission text) with every copy. One condition: **a business that operates a
Model-as-a-Service, or an organisation with more than $1B in revenue, needs Mistral's commercial licence before any
use.** (MaaS = third parties get meaningful control of the inputs or parameters through an API; end-user products with
the model embedded in specific features, and pure relays, are not covered.) Your own PC and your own agents are not a
MaaS business.

At download the setup shows a short notice and installs `LICENSE.mistral5` next to the model (as for Hy4-Flash):

> a MaaS business or a >$1B organisation needs Mistral's commercial licence

The GGUFs carry the full text in their metadata (`general.license.text`); the release card adds that use "must not
infringe third-party rights".

## The files

Saguaro makes no quants: the setup offers only published GGUFs, read as published (each pinned by its Hugging Face
revision and sha256 at download, nothing re-quantized), and imports community GGUFs as they are.  The menu is the
same on every PC - nothing hidden by a host class; each entry shows its size and whether it fits this PC (too big =
a warning and a confirm, never refused), and the per-host defaults stay TODO markers until the G3 rows exist.

**Nano**, the menu's five published files (ggml-org's and unsloth's GGUF repos), each pack the model file(s) + the
shared MTP head:

| Pack | From | Size | What it is |
| --- | --- | ---: | --- |
| Q2_K | ggml-org | 44.2 GB | the first screen's small file: Q2_K experts beside MXFP4 ones |
| MXFP4 | ggml-org | 53.4 GB | the first screen's primary: MXFP4 experts, Q8_0 dense |
| UD-Q2_K_XL | unsloth | 38.3 GB | the smallest file offered - under "more published files" |
| UD-Q3_K_XL | unsloth | 49.9 GB | a larger file than UD-Q2_K_XL, closer to the original |
| UD-Q8_K_XL | unsloth | 58.0 GB | the largest file offered - two shards; MXFP4 experts, BF16 dense |
| MTP | ggml-org | 3.53 GB | the MTP drafter (its own head and embedding), shipped with every pack |

The first screen is Q2_K and MXFP4; UD-Q2_K_XL, UD-Q3_K_XL and UD-Q8_K_XL sit under "more published files".  No
mmproj is downloaded: text only in this release (the model host serves no pictures).  UD-IQ2_XXS (two IQ4_XS tensors)
and UD-IQ3_XXS (six Q3_K expert tensors) are held: neither tensor type is in the engine's `type_supported()` until
nc-gl-quant-types merges - their pins stay on record, and they return as published then.  UD-Q4_K_XL left the menu
(its composition is the MXFP4 file's); it stays importable as published.

**Flash is not offered in this release** (above).  Its catalog entries - ggml-org's MXFP4 (233 GB) and Q2_K (192 GB)
with their MTP heads, and the community's Xylolabs / magnitudedev files - stay pinned, so Flash returns as published
when a measured run on Saguaro's engine shows.

A community quant that changes or disappears is not a dead end: the setup records the file's sha256 and repo
revision, the accuracy check runs per file, and ggml-org's files stay the primary.

## Context

Up to the trained reach, 1,048,576 tokens (1 M), native. The K/V is int8 at every context - the plan's rule, no
FP16 and no nvfp4 - and the indexer's keys with it:

| | Per token | 1M | Where it lives |
| --- | ---: | ---: | --- |
| Main K/V (9 attention layers, int8) | 4,752 B | 4.98 GB | VRAM window, then host RAM: decode gathers only the 2,048 picked rows a layer |
| Indexer keys (int8) | 1,188 B | 1.25 GB | VRAM: every decode step scores all of them |
| GDP recurrent state | - | 31.7 MB fixed | VRAM (parkable with the conversation) |

A conversation at 1 M holds 6.23 GB (5.80 GiB) of K/V and keys. On a Tesla P40 the small file runs 256K by default;
1M loads with an over-allocation warning - loud on the context bar - and is never refused; the bigger files load
there with a loud warning too, never refused.

## Text only in this release

The model host serves no pictures in this release: no mmproj is downloaded and the setup's menu is text only.  The
Pixtral tower is part of the model's design (above); when picture serving returns to this family, it returns with
the tower's published mmproj GGUF - nothing of it ships now.

## Thinking, sampling, tool calls

- **Reasoning effort:** low / high / max. A reasoning run leaves 32K tokens for the answer itself.
- **Sampling defaults** (the model card's): temperature 1.0, top_p 1.0, min_p 0.005.
- **Tool calls:** the [TOOL_CALLS] / [ARGS] format, streaming as they generate, in-string markers included; the
  OpenAI- and Anthropic-compatible APIs, streaming and stop, as for the other models.
- **Drafting:** the model's own MTP head (1 layer, depth 3) drafts tokens ahead; every draft is verified, so greedy
  answers are identical with drafting on or off.
- **Several conversations at once:** the engine decodes them together in one batch, and the dense part of the model
  - which dominates decode here - is shared by the rows.

## What fits where

It runs on NVIDIA from Pascal (compute capability 6.1) on, and on AMD (ROCm); the Mac's Metal kernels are planned
inside metal-unify.  The plans' figures below are before any measurement; the engine's own `--plan` answers for your
cards once it ships.  The menu is the same on every PC: every offered pack is there with its size and a fit line -
too big for this PC is a warning and a confirm, never refused (the experts a card does not hold are computed from
RAM, the rest read from the SSD):

| PC | Nano |
| --- | --- |
| Four 16 GB cards (a Tesla T4 box) | every offered pack fits with all experts resident; no expert leaves VRAM at one to two conversations |
| One 16 GB card (an RX 9070 XT) | Q2_K or a larger file; the experts that do not fit are computed on the CPU's lane, the rest on the card; a game wins the PC back |
| A Tesla P40 (24 GB) | the menu's files run with the experts in RAM; the larger ones load with a loud warning, never refused |
| A Mac (32 GB) | not offered here yet - the Metal kernels are planned inside metal-unify |

Flash is not offered in this release (above); when it returns, only the big servers hold it whole - its experts alone
are 215.6 GB in MXFP4 - and the rest streams from the SSD, with a warning.

## Speed

(measured at release)

## What is not supported yet

- **Turbo:** none yet - the family declares no turbo mode.
- **Ablation / steering, a family-only planner, SYCL:** all skipped for now; they come back when a lossy Turbo mode
  exists for this model.
- **FP8:** not in this release - BF16 as Mistral released it, no FP8 rounding and no FP8-checkpoint input; FP8 matrix
  hardware, where it pays, is on the after-1.4 list.
- **Saguaro-made quants:** never - published files only, read as published.