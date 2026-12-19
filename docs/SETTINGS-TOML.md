# settings.toml: the user page

`config/settings.toml` is the list of every setting Saguaro takes. This page tells you where the file lives, how your
values are read, the settings people change most, how to find any other one, and what the over-allocation WARNING
means. The full table of every setting is generated from the schema and lives at the end of [SETTINGS.md](SETTINGS.md).

## Where the file lives

The schema ships with Saguaro at `config/settings.toml`, in the `config/` folder of your install. You do not edit it.
It is the reference: one `[settings.name]` entry per setting, with its type, default, range and a one-line doc. Your own
values go in your model config JSON, in its `"settings"` block. The setup writes these configs as
`saguaro-<model>.json` beside `saguaro.py`, in the Saguaro folder. The Models page edits the same files. The repo's
`configs/` folder holds sample configs, not your run configs. An unknown or invalid key in your `"settings"` block
stops the load and names the key and the rule it serves: that is the schema's contract (rule CFG-1, error ERR-12), and
the stop is the caller's (P3). The start does not run the check yet. Today the enforcement point is the self-check: you
can check a config yourself before a start:

```
python3 tools/settings_schema.py <config.json>
```

It prints every problem with the key's path and exits 0 when the config is clean.

## Precedence: the schema, your config, and env

- The schema decides the default of every key you leave out. An absent setting resolves to its schema default.
- Your config's `"settings"` block decides every value you set. A table merges over its fields' defaults.
- A request's own sampling fields always win over the config's `sampling` defaults.
- The command line's old flags keep working. The old flags (`--port`, `--gpu`, `--context`) and the old config keys
  (`gpu`, `port`, `sampling`) work exactly as before. A start that uses an old form prints one line naming the settings
  key that replaces it.
- No setting in `settings.toml` comes from a `SAGUARO_*` environment variable. Every entry says `env = false`. The
  `SAGUARO_*` names are the engine's own older layer, documented in [SETTINGS.md](SETTINGS.md). A new setting goes to the
  schema, never to env.

## The settings people change most

- `max_context`: the context length in tokens. A request that fits is answered. Default 32768; the setup picks a per
  family value when you leave it out.
- `parallel`: how many requests are answered at once, 1 to 32. The family caps it: GLM-5.3-Flash, DeepSeek-V4.1-Flash
  and MiniMax-M3.1-Flash at most 8; Qwen3.8-Flash-Next up to 32.
- `gpus`: the GPUs the model runs on, as nvidia-smi (CUDA) or the KFD topology (HIP) numbers them. Several split the
  layers across them. Default `[0]`.
- `host`: where the server listens. `127.0.0.1` is this PC only; `0.0.0.0` also your network, so set `api_key` too.
- `port`: the dashboard's and the API's port. Default 8080.
- `api_key`: the key the API and the dashboard require. Empty means no key.
- `allow`: the networks that may connect, for example `192.168.40.0/22`. Empty means every client.
- `ram_budget_gib`: how many GB of RAM the model holds. The rest is read from the SSD. `"auto"` asks the setup's RAM
  question.
- `vram_reserve_mib`: the VRAM left free on each GPU for the driver and the desktop. `"auto"` is the setup's per-card
  rule.
- `idle_unload_s`: unload the model after this many seconds without requests. The next request loads it again. `0` never
  unloads.
- `session_saves`: when saved conversations reach the disk: `on`, `evict` or `off`.
- `drafting`: whether the drafter runs: `auto`, `measure`, `on` or `off`.
- `reasoning_effort`: the thinking level a request runs at when it names none. A named effort, or DeepSeek's budget 1 to
  100. `"auto"` is the model's own.
- `thinking_budget`: cut a conversation's thinking at this many tokens. `"model"` is the model's own budget; `0` is no
  limit.
- `sampling`: the defaults for the sampling fields a request leaves out, so a plain client gets configured sampling
  instead of greedy.
- `open_browser`: `false` and a start never opens the browser.
- `turn_log`: `true` records every turn as one JSON line beside the engine log; a string is that path.
- `aliases`: other names this model answers to.
- `loop_guard`: the loop guard, on unless `false`.

## How to find any other setting

- The full table is generated from the schema and lives at the end of [SETTINGS.md](SETTINGS.md): every key with its
  type, default, range, the old flag or key it replaces, the rule and a one-line doc.
- The schema itself is one `[settings.name]` entry per key at `config/settings.toml`: type, default, `min`/`max` or
  `choices`, `doc` and `replaces`.
- The validator names any key you got wrong: `python3 tools/settings_schema.py <config.json>` prints every unknown key,
  type error and range error with the key's path and its rule id.
- A start that uses an old flag or key prints one line naming the settings key that replaces it.

## The over-allocation WARNING

Over-allocating means asking for more memory than the box has: a long context, many parallel conversations, a big model
on a small card. The promise is a WARNING, never a silent refusal: an over-allocated config loads, and the part this
machine cannot back is flagged everywhere it shows. The planner is in the build: both the setup and the update ask the
engine's plan (`--plan --json`) for a config before they commit to it. An engine with a planner answers it; one with
no planner to ask goes on as before, and the setup's fit rules price the layouts until its engine plans.

- The setup's plan check: the engine the setup just built answers `--plan --settings-file <config> --json` for the
  config it wrote. A config that fits goes on. A config that asks for more than the machine can back shows the need
  against the have and the planner's suggestions, and offers the nearest valid pair: (1) write it to the config,
  (2) keep this config - it loads, flagged, (3) go back and choose again. Unattended (`--yes`, no terminal, systemd)
  takes (1). The one setup refusal is the planner offering no size at all: the model cannot run on this machine at
  any context or any number of answers at once, and that refusal carries the numbers (PLAT-5).
- The update checks every installed config against the new release's planner before it commits to it (CTX-8, D-033;
  [SETUP.md](SETUP.md) carries the full flow). An over-allocated config - every card holds its share and only the
  context's full depth is short of host RAM - warns with the numbers and goes on (D-041). A config a card cannot hold
  stops the update: at a terminal it offers the three choices (write the suggested valid context to the config, keep
  the config as it is, or cancel and stay on the current release); unattended (`--yes`, a service, no terminal) it
  stops before switching, keeps the old release, and notes the block under `/health` until an update completes.
- At load, the engine's plan gate refuses one thing only: the model that physically cannot run, the weights that must
  stay past a card's capacity, with the one ERR-12 `config_invalid` line carrying the numbers (need vs have per
  device and host, the largest term, the suggestions), before the weights load. An over-allocated context is never
  refused at load or anywhere (CTX-7, D-041): the load goes on, the load line warns with the numbers
  (`OVER-ALLOCATED`: guaranteed vs configured, the shortfall per place), and `/metrics`, `/health` and the Monitor
  page flag the part this machine cannot back.
- `force_config` is withdrawn (D-041): there is no force key any more, and over-allocation is reported, never forced.
  A config still naming it gets one warning line and is otherwise ignored.
- While running, memory pressure meets the give-way first: the model gives memory back in a fixed order, and a request
  waits with heartbeats. A conversation that grows past the guaranteed context is answered while the give-way finds
  room. A refusal is the last resort, never a crash (D-053/D-054): when the need is past everything the engine can
  free, the request ends with a clear error carrying the numbers and the way out - a shorter conversation, fewer at
  once, or more memory to start with - never a wait for ever, and never the OOM killer, because the engine refuses a
  pin that would cross the host reserve before the kernel's OOM killer would act. The one size refusal at admission
  stays ContextTooLong: a conversation whose prompt cannot fit `max_context` even alone is refused with its sizes.
  The server still answers the engine's memory exhaustion with the retryable 503 (the engine goes on; the client may
  try again); removing that path is an owed migration item.
- A start can also say `RAM is tight` when the experts leave little RAM for the rest of the PC. It suggests closing
  programs or a smaller quant. It is a warning, not a refusal, and it works today.