# Upgrading from 1.3 to 1.4

1.4 is the rework of the engine and the server. The first prerelease, 1.4.0-beta.1, is the foundation of that rework.
It does not change how a model answers. It is a test release for the gates on every host, not a release candidate.

This page lists what a 1.3 user will notice when 1.4 replaces 1.3. A feature that is not built yet is marked
"planned" with the phase that builds it. Back to the [README](../README.md).

## Config changes

### settings.toml

1.4 adds `config/settings.toml`, a typed, validated user-settings file. A new setting goes to this file, never to a
`SAGUARO_*` environment variable. The first keys are `force_config`, `memory_mode`, `ram_cap_mib`, `vram_cap_mib`,
`full_context_conversations`, `turbo` and `ignore_machine_profile`. The file and its validator are built (P2a). P6
completes the file.

### Removed SAGUARO_* switches

1.4 removes some `SAGUARO_*` environment switches. `SAGUARO_ELASTIC_SLOTS_MIB` is removed (P3). Every
`SAGUARO_*_SLOT_DIR` is removed (P7). `SAGUARO_GLM_BESIDE_STREAM` is removed with the GLM port (P7). Setup keeps
refusing `--backend intel` (D-016).

### Config validity check

planned (P3). The load checks a config's guarantee against the box's VRAM and RAM. A config whose guarantee cannot
physically exist is rejected with numbers and a valid suggestion. The setup offers the suggestion. `force_config`, set
in the config file only, accepts an invalid config and runs it shared, labelled FORCED. During `--update`, an invalid
config is not silently switched to. A terminal offers the suggested valid context, `force_config`, or cancel. An
unattended update stops before switching and the old release keeps running.

## Memory accounting on the Monitor

planned (P3). The Monitor shows the new memory accounting: a red context segment and an over-allocation notice.

## Priority ranks

planned (P5). Requests get priority ranks 0-9, replacing high/normal/low. A higher rank gets precedence and a larger
share. Rank 0 is idle time only. A client may request a lower rank than its principal's, never higher. Behind
llama-swap the default rank is 5, so a request there may only lower its rank.

## Turbo per chat

planned (P6). Turbo is the lossy fast mode. The per-chat Turbo button is the explicit opt-in. Chats start off. The
model config makes Turbo available and sets its level. When Turbo is unavailable there is no button and a request
cannot enable it. Turbo and exact caches never cross.

## Removed pieces

The SYCL (Intel) target is removed. Intel comes back as a planned runtime backend. Setup keeps refusing
`--backend intel`.

## Windows builds

1.4 builds every family on Windows, with CUDA and HIP, in CI. CI builds exactly what ships.

## Update path

Update with `./saguaro.sh --update`. It fetches and checks out a ref, then rebuilds the engines of every installed
config whose source changed. It never starts a server. The stock `--update` verifies the build stamp and rebuilds from
a clean build dir on mismatch. The 1.3.x line keeps hotfixes on `release/1.3.x`.