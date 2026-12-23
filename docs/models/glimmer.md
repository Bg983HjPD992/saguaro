# Muse Glimmer 1.5 30B

**[Muse-Glimmer-1.5-30B](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B)** (Meta; 27.8 B text parameters,
dense - no experts - beside a 1.8 B vision tower, 29.6 B in all) is a small general model with a **1 M context**, on
Saguaro's model host, `saguaro-model`.  The setup offers it now: pick Muse Glimmer in the model list, or
`./saguaro.sh --setup --model glimmer` - the menu asks the pack (the first screen's Meta INT4 Q4_K, the default,
unsloth's UD-Q5_K_M and ggml-org's Q8_0, and beside them Q4_K_M, UD-Q5_K_XL and UD-Q6_K_XL under "more published
files").  Speed tuning continues through the 1.4.x releases.  It is text only in this release - the model host serves
no pictures - and it stays an extra model: no PC's default moves to it.

Back to [the models](../MODELS.md) and the [README](../README.md).

## What it is

A dense causal transformer: 52 layers in a local-local-local-global pattern - 39 sliding-window layers (window 2048)
and 13 global layers with no position encoding - GQA 32 Q / 2 K/V heads of 128, a sigmoid output gate before the
output projection, SwiGLU 6656 -> 19,968, a 202,048-token vocabulary, logits scaled and tanh-softcapped. The vision
tower is a ViT-G/14 (50 layers) for pictures and video. A DFlash-2 block drafter (5 layers, block 16) drafts ahead of
the model and every draft is verified.

Dense means every weight is read for every token: there are no experts to give way, and long prompts read slower than
on the mixture-of-experts models - that is physics, not code. In exchange the whole model is one piece: it fits one
card, and a conversation's K/V is small.

## The licence, and the notice at download

**Apache-2.0, plus the Muse Glimmer Usage Policy.** Apache-2.0 permits use, modification, redistribution and
commercial use, with the licence and the notices kept. The Usage Policy forbids listed uses (illegal activity,
weapons, critical infrastructure, deception, malware and others), says the model is not for people under 18, asks
deployers to disclose known dangers and never to present outputs as human-written. There is no MaaS or revenue
clause.

At download the setup shows two lines and installs the repo's `LICENSE` and `USAGE_POLICY.md` next to the model:

> Muse Glimmer is Apache-2.0 with the Muse Glimmer Usage Policy: LICENSE and USAGE_POLICY.md are installed next to
> the model.
>
> Not for users under 18.

## The files

Every file the setup offers is a published one, pinned by its Hugging Face revision and sha256; the download checks
each file's sha256. Saguaro makes no quant of its own and nothing is re-quantized.  The menu is the same on every PC -
nothing hidden by a host class; each entry shows its size and whether it fits this PC (too big = a warning and a
confirm, never refused).  Every pack is the model file + its DFlash-2 drafter, and no mmproj is downloaded: text only
in this release (the model host serves no pictures).

The menu's six packs, the first screen's three first - the default is Meta's INT4 Q4_K, the model's own trained
recipe (weights INT4, activations and K/V quantisation-aware-trained):

| Pack | From | Model | Drafter | What it is |
| --- | --- | ---: | ---: | --- |
| INT4 Q4_K | meta-models | 15.69 GB | 1.88 GB | the default - Meta's trained recipe; best for every PC, one card or fewer |
| UD-Q5_K_M | unsloth | 19.19 GB | 2.96 GB | a larger file than the default, closer to the original; best for a 24 GB card |
| Q8_0 | ggml-org | 29.61 GB | 2.96 GB | the largest file offered, closest to the original; best for a big card or a multi-card server |
| Q4_K_M | ggml-org | 19.25 GB | 2.96 GB | a larger file than the default, closer to the original - under "more published files" |
| UD-Q5_K_XL | unsloth | 21.78 GB | 2.96 GB | a larger file than UD-Q5_K_M, closer to the original |
| UD-Q6_K_XL | unsloth | 26.25 GB | 2.96 GB | the largest unsloth file offered - larger, closer to the original |

From [meta-models/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF),
[ggml-org/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/ggml-org/Muse-Glimmer-1.5-30B-GGUF) and
[unsloth/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF), each at its pinned
revision.

Importable as published - matched by size and sha256, `./saguaro.sh --import-model FOLDER` - only the files the
engine can read in this release: the menu's six packs' files, ggml-org's Q4_0 drafter (1.57 GB), and unsloth's
UD-Q4_K_XL (15.69 GB), UD-Q5_K_L (19.77 GB) and Q4_K_M drafter (1.88 GB).  The rest are held, not importable: the
IQ2..IQ3 / Q2_K_XL / Q3_K_XL / UD-IQ4_XS and BF16 files (their tensor types are not in the engine's `supported()`
until nc-gl-quant-types merges), every mmproj (text only in this release) and unsloth's NVFP4 files (Blackwell-only -
not for the cards Saguaro supports).  A held file is not offered and not importable until it returns; its pin stays
on record.

## Context

Up to the model's own reach, 1,048,576 tokens (1 M). The K/V is small. The default is the format the model was
trained in - global K/V in INT4 (group 32) - with INT8 one config setting away; both are checked against the FP16
reference before they ship:

| | Per token | 128K | 256K | 1M |
| --- | ---: | ---: | ---: | ---: |
| Global K/V, 13 layers, INT4 (the default) | 4,160 B | 0.51 GiB | 1.02 GiB | 4.06 GiB |
| The same in INT8 (the config setting) | 6,760 B | 0.83 GiB | 1.65 GiB | 6.60 GiB |

The 39 local layers are a fixed 82 MB ring a conversation (window 2048 + 16); the drafter adds a fixed 42 MB. The
global K/V lives in VRAM, then in host RAM as a conversation grows. FP16 K/V is not offered - it is the accuracy
checks' base.

## Text only in this release

The model host serves no pictures in this release: no mmproj is downloaded and the setup's menu is text only.  The
vision tower is part of the model's design (above); when picture serving returns to this family, it returns with the
tower's published mmproj GGUF - nothing of it ships now.

## Thinking, sampling, tool calls

- **Reasoning effort** low / medium / high / xhigh - the template's "Reasoning strength" 8 / 32 / 256 / 512. The
  default is **xhigh**; "thinking off" is low (there is no "off"); a client's "max" reads as xhigh. A reasoning run
  leaves 32K tokens for the answer itself.
- **Sampling defaults** (the model's own `generation_config.json`): temperature 1.0, top_p 0.95, top_k 64.
- **Tool calls** in the ATEM format, streaming as they generate: named tools, deferred tools (a name and a
  `tool_search` tool) in namespaces, a required call prefilled. The OpenAI- and Anthropic-compatible APIs, streaming
  and stop, as for the other models. A turn ends on the end-of-text or end-of-turn marker.
- **Several conversations at once:** the engine decodes them together, and the dense weights are read once a step
  whatever the row count, so a few conversations cost little more than one until the card's int8 units saturate.

## What fits where

It runs on NVIDIA from Pascal (compute capability 6.1) on - the Tesla P40 on its FP32 / DP4A kernels - and on AMD
(ROCm); the Mac's Metal kernels are planned inside metal-unify. The plans' figures below are VRAM and RAM arithmetic, before any measurement; the engine's own
`--plan` answers for your cards once it ships. Conversations are what the card holds beside the model:

| PC | Layout | Weights a card | Conversations at 1M / 256K / 128K |
| --- | --- | ---: | --- |
| Four 16 GB cards (a Tesla T4 box) | tensor parallel over all four | 3.47 GiB | 4 / 18 / 34 |
| One 16 GB card (an RX 9070 XT) | Q4_K with ~10% of the FFN rows on the CPU | 12.80 GiB | one conversation, up to ~360K |
| A Tesla P40 (24 GB) | Q4_K + the drafter, one card | 13.89 + 1.74 GiB | 256K default; 1M for one conversation |
| A Mac (32 GB) | Q4_K + the drafter, inside 24.5 GiB | 14.60 GiB | 1 / 6 / 12 |
| One T4 or 16 GB RTX | as the 16 GB card row: the CPU slice + a short context | ~12.8 GiB | 0 / 1 / 3 |
| A 24 GB card (3090 / 4090 / 7900 XTX) | one card + the drafter | 13.89 GiB | 1 / 5 / 10 |

On the P40 the 1M conversation is allowed but loud on the context bar, one conversation at a time. On a 16 GB card a
game wins the PC back: the engine pauses and gives back what it can while it plays.

## Speed

(measured at release)

## What is not supported yet

- **Turbo:** none yet - the family declares no turbo mode; it comes back when a lossy one is proposed for this model.
- **NVFP4 files:** Blackwell-only (above) - never offered on the cards Saguaro supports.
- **A default:** it stays an extra model whatever the tests say; the setup never recommends it in a PC's default.