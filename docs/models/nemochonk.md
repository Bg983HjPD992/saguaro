# NemoChonk - Mistral 5 Nano and Flash

**NemoChonk** is Mistral 5's mixture-of-experts family. It is new in 1.4.0 and runs on Saguaro's model host, the
program `saguaro-model`. There are two sizes:

- **Nano** - [NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview):
  95.2 B parameters, 6.7 B used for each token.
- **Flash** - [NemoChonk-Flash-422B-A24B-Preview](https://huggingface.co/mistralai/NemoChonk-Flash-422B-A24B-Preview):
  422 B parameters, 24 B used for each token. Its files are 192 GB and more, so on most PCs a large part is read from
  the SSD, which is slow.

What to know first:

- **Text only for now.** The model itself can read pictures. Saguaro refuses them for this model.
- **NVIDIA and AMD.** There is no Mac version.
- **Not fully tuned yet.** Only Nano on four Tesla T4 cards has a measured speed ([below](#speed)).
- **An extra model.** It is no PC's default. Pick NemoChonk in the setup's model list, or run
  `./saguaro.sh --setup --model nemochonk`; it then asks for the size (`nemochonk-nano` and `nemochonk-flash` name one).

Back to [the models](../MODELS.md) and the [README](../../README.md).

## The licence

The weights are under Mistral's **Mistral 5 Ecosystem Open-Weight** licence. You may use, copy, change, share and sell
them, and fine-tune them, if you keep the notice with every copy. One condition: **a business that runs a
Model-as-a-Service, or an organisation with more than $1B in revenue, needs Mistral's commercial licence before any
use.** Read `LICENSE.mistral5` in the model's repository before you use it.

## The files

Saguaro makes no quant of its own for this family. It reads the published files as they are.

**Nano:**

| File | From | Size | What it is |
| --- | --- | ---: | --- |
| MXFP4 | [ggml-org](https://huggingface.co/ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF) | 53.38 GB | the one measured below |
| UD-Q4_K_XL | [unsloth](https://huggingface.co/unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF) | 53.38 GB | in two parts; in spite of its name its experts are MXFP4 too |
| Q2_K | ggml-org | 44.22 GB | smaller: part of the experts in Q2_K |
| UD-IQ2_XXS | unsloth | 26.76 GB | the smallest |
| MTP | ggml-org | 3.53 GB | the drafter (optional) |

**Flash:**

| File | From | Size |
| --- | --- | ---: |
| MXFP4 | [ggml-org](https://huggingface.co/ggml-org/NemoChonk-Flash-422B-A24B-Preview-GGUF) | 233 GB |
| Q2_K | ggml-org | 192 GB |
| MTP (the drafter, optional) | ggml-org | 9.44 GB |

**What the engine can read.** A file runs when all its weights are in these formats: F32, F16, BF16, Q8_0, MXFP4,
Q6_K, Q5_K, Q4_K, Q2_K, IQ3_S, IQ3_XXS, IQ2_S, IQ2_XS, IQ2_XXS, IQ1_S. It does not read Q3_K weights, so a Q3_K file
does not load.

## Where the experts live

The most-used experts are kept in VRAM, others in RAM, and the rest is read from the SSD. Experts that are not on a
card are computed by the CPU. With several cards the layers are shared out over them. Two cards that can copy directly
to each other work as a pair and share their experts.

## Context

Up to 1,048,576 tokens (1M), the length the model was trained for. The K/V (the memory of the conversation) is INT8.
For Nano:

| | Per token | 1M | Where it lives |
| --- | ---: | ---: | --- |
| K/V | 4,752 B | 4.98 GB | the newest part in VRAM, the rest in RAM |
| Search keys | 1,188 B | 1.25 GB | VRAM |

## Speed

| Model and file | Hardware | Conditions | Writing | Reading |
| --- | --- | --- | ---: | ---: |
| Nano, MXFP4 | 4x Tesla T4 | one chat, no drafting, 1.4.0 before release | 19.9 tokens/s | 143 tokens/s (a 512-token prompt) |

All experts were in VRAM. No other machine and no other file has been measured, and there is no figure for Flash.

## Thinking and sampling

- **Reasoning effort:** low, high or max. The default is high.
- **Sampling defaults** (the model card's): temperature 1.0, top_p 1.0, min_p 0.005.
- **Tool calls** work through the OpenAI- and Anthropic-compatible APIs, as for the other models.
- **Drafting** is off unless the config asks for it (`"draft"`).

## Not supported yet

- Pictures.
- The Mac.
- Turbo.
- `logit_bias`: a request that sets it is refused with a message.
