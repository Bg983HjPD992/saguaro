# Saguaro 1.4.0

1.4 replaces the 1.3 line. Its main change is how memory is handled: a conversation that needs more memory waits for
it instead of being refused, and a setup that asks for more than the machine has gets a warning instead of a stop.

To upgrade from any 1.3.x, run `./saguaro.sh --update` and restart Saguaro.

## What is new

- **Memory.** When the Qwen engine loads, it works out what your context and your number of parallel answers need on
  each card and in RAM. If the machine is short, it says what is missing and which context fits, and loads anyway.
  While it runs, a conversation that needs more room waits while the expert cache and idle conversations give some
  back. Answers get slower instead of failing. An error for lack of memory is the last resort.
- **Two new models, text only for now.** [NemoChonk](models/nemochonk.md) (Mistral 5 Nano and Flash) and
  [Muse Glimmer 1.5 30B](models/glimmer.md) run on a new shared engine program, `saguaro-model`, on NVIDIA and AMD.
  There is no Mac version. Neither is fully tuned yet. NemoChonk Nano (MXFP4) on 4x Tesla T4 writes 19.9 tokens/s
  with one chat and no drafting, and reads a 512-token prompt at 143 tokens/s. Glimmer has no measured speed yet.
- **A list of settings.** `config/settings.toml` names every user setting with its type, default and range. Your
  options and config keys from 1.3.x work as before; keep using them. The newer settings go into the config's
  `"settings"` block. [SETTINGS-TOML.md](SETTINGS-TOML.md) says which goes where. An API key, address or list of
  allowed clients that is set only in that block stops the start with a message, because it is not read there.
- **Holding your GPUs for other work.** `./saguaro.sh --hold-cards "<reason>"` keeps Saguaro off the cards until you
  run `--release-cards`, or for a time with `--for 2h` or `--until HH:MM`. `--cards 0,1` holds only some. A start
  during a hold stops at once with exit code 75. No hold lasts longer than 24 hours.
  ([How to use it](USING.md#holding-your-gpus-for-other-work))
- **Mac: correct token positions.** Since 1.3.4, reply tokens could get wrong positions with pictures on and several
  chats at once. This is fixed. Drafting now gives the same text on every start, and stays on by default.
- **Mac: more room left on the GPU.** With experts streamed from the SSD, the engine now leaves 3 GB of the GPU's
  memory share free. If the config asks for a larger expert area, the engine makes it smaller and says so in the log:
  on an M2 Max with 32 GB, 14.4 GB becomes 12.79 GB. Measured on that Mac with Qwen4-35B-A3B UD-Q4_K_XL and
  2K-token prompts: two chats at once write 27.6 tokens/s together (1.3.13: 28.1), one chat 25.0 (1.3.13: 24.6).
- **Pictures do not wait.** A question with a picture no longer waits until a running text answer has ended.

## Before you update

1. **Saved conversations are a cache.** A saved conversation belongs to the model, the settings and the engine version
   that wrote it. When one of those changes, the next start can delete it. Saguaro then reads the conversation again
   from its text, which takes longer once. If you want to go back to 1.3.13 with the saves, copy
   `var/models/<model>/sessions` first.
2. **On the Mac all saved conversations start fresh.** The older files can hold the wrong positions, so the first
   start of 1.4.0 deletes them.
3. **Some switches are settings now.** 18 `SAGUARO_*` switches from 1.3.11 no longer work. A start names the ones you
   still set. Look up the new name in [UPGRADING-1.4.md](UPGRADING-1.4.md#switches-that-are-settings-now).
4. **Card holds on Linux need one step as root,** so that every user's hold counts. The setup does it when it runs as
   root. Otherwise put the line `d /run/saguaro 1777 root root -` in `/etc/tmpfiles.d/saguaro.conf` and run
   `sudo systemd-tmpfiles --create /etc/tmpfiles.d/saguaro.conf`. Without it, only your own holds and root's count.
5. **llama-swap users:** put `tools/card_hold.py guard` in front of other programs that use the cards. It runs the
   command only when no hold covers its cards, and exits with code 75 otherwise:

       /bin/sh -c "exec python3 /path/to/saguaro/tools/card_hold.py guard --cards 3 -- env CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=3 llama-server ..."

## Going back

```
./saguaro.sh --update --ref v1.3.13
```

Then restart Saguaro. Your configs stay as 1.4 left them; where the update changed one of your switches, the old copy
is beside it (`.bak-<date>-...`). Conversations saved by 1.4 start fresh.

## Known differences

- **The same question can get slightly different words than in 1.3.x,** also at temperature 0. On the Tesla P40 one
  group of calculations now adds its terms in another order, and memory is given back at other moments. On the Mac the
  two fixes above change the text. On the Tesla T4 and the RX 9070 XT we found no cause in the code for a difference.
- **`p40_expert` is on by default on the Tesla P40** (it was off in 1.4.0-rc1). It is faster for Qwen4's Q5_K and Q6_K
  experts and adds the same terms in another order, so a near-tie can pick another word. `"p40_expert": false` in the
  config's `"settings"` block turns it off.
- **No expert is left out unless you ask for it.** Up to 1.4.0-rc1, a config with one conversation at a time could skip
  rarely used experts that were not in VRAM, on NVIDIA cards and the RX 9070 series. That is off now;
  `SAGUARO_ROUTE_TAIL_SKIP=7` in the config's `"env"` turns it back on.
- **Turbo is the one mode that trades accuracy for speed.** It is available only when the model's config says so, and
  each chat turns it on for itself.

The full upgrade list is in [UPGRADING-1.4.md](UPGRADING-1.4.md). The changelog entry is in
[CHANGELOG.md](../CHANGELOG.md).
