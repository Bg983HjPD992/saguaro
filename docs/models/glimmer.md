# Muse Glimmer 1.5 30B

**[Muse-Glimmer-1.5-30B](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B)** (Meta) is a dense model: 27.8 B
text parameters, no experts, with a context of up to 1M tokens. It is new in 1.4.0 and runs on Saguaro's model host,
the program `saguaro-model`.

- **Text only for now.** The model itself can read pictures and video. Saguaro refuses them for this model.
- **NVIDIA and AMD.** There is no Mac version.
- **Not fully tuned yet.** There is no measured speed to quote.
- **An extra model.** It is no PC's default. Pick Muse Glimmer in the setup's model list, or run
  `./saguaro.sh --setup --model glimmer`.

Back to [the models](../MODELS.md) and the [README](../../README.md).

## What it is

52 layers: 39 look at the newest 2,048 tokens only, and 13 look at the whole conversation. Dense means that every
weight is read for every token. There are no experts to move to RAM, so the model is fastest when all of it is on the
cards.

## The licence

**Apache-2.0, plus the Muse Glimmer Usage Policy.** Apache-2.0 allows use, modification, redistribution and commercial
use, with the licence and the notices kept. The Usage Policy forbids listed uses (illegal activity, weapons, critical
infrastructure, deception, malware and others). It says the model is not for people under 18, and asks those who
deploy it to disclose known dangers and never to present its output as written by a human. Read `LICENSE` and
`USAGE_POLICY.md` in the model's repository before you use it.

## The files

Saguaro makes no quant of its own for this model. It reads the published files as they are. The default files are
Meta's own INT4 ones, from
[meta-models/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF):

| File | Size | What it is |
| --- | ---: | --- |
| `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` | 15.69 GB | the model |
| `dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` | 1.88 GB | the DFlash-2 drafter (optional) |

ggml-org's Q8_0 (29.6 GB) and Q4_K_M (19.3 GB) files are larger choices.

**What the engine can read.** A file runs when all its weights are in these formats: F32, F16, Q8_0, Q6_K, Q5_K,
Q5_0, Q4_K, Q4_0, Q3_K, Q2_0, IQ4_NL, IQ4_XS. It does not read Q2_K, IQ2, IQ3, BF16 or NVFP4 weights, so the files
with those names do not load.

## Context

Up to 1,048,576 tokens (1M). The K/V (the memory of the conversation) is INT4, the format the model was trained with:

| | Per token | 128K | 256K | 1M |
| --- | ---: | ---: | ---: | ---: |
| K/V of the 13 whole-conversation layers | 4,160 B | 0.51 GiB | 1.02 GiB | 4.06 GiB |

The other 39 layers use a fixed 82 MB for each conversation.

## Several cards

The model can run on one card, or share its layers over several. On pairs of cards each layer can also be split
between the two cards of a pair. On one card too small for the whole model, part of the work runs on the CPU, which
is slower.

## Thinking and sampling

- **Reasoning effort:** low, medium, high or xhigh. The default is **xhigh**. The model has no "off": asking for no
  thinking gives low.
- **Sampling defaults** (the model's own): temperature 1.0, top_p 0.95, top_k 64.
- **Tool calls** work through the OpenAI- and Anthropic-compatible APIs, as for the other models.

## Not supported yet

- Pictures and video.
- The Mac.
- Turbo.
- `logit_bias`: a request that sets it is refused with a message.
