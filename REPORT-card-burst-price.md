# REPORT - card-burst-price

Task: `PLAN-card-burst-price.md`. Write `scratch/card-burst-price/run.sh` - the manager's card-window script that prices QFN verify rounds (T = 1..8) with `--spec-oracle` at `--spec 3` and `--spec 8` on three of burst-replay's edit-heavy turns, and A/Bs burst-a's `SAGUARO_BURST_EDIT` switch on the same turns - test its dry run, and report. No GPU was touched anywhere in this run.

## What changed

Two commits on `saguaro/q1-card-burst-price`:

1. **`e7c3fc9e7` - merge `saguaro/q1-burst-a` (the base).** The plan says to base this card on `saguaro/dev` with `saguaro/q1-burst-a` merged in first, because the burst A/B mode needs the `SAGUARO_BURST_EDIT` switch (the suffix drafter's forward cursor + `DraftPolicy`'s streak trigger, wired at the three solo propose sites, default off). Merged with `git merge --no-ff --no-commit`, then `git rm -f`'d the two task files (`REPORT-burst-a.md`, `REVIEW-RESULT.md`) before committing - the house way, the same drop the burst-replay merge did (`6138a04be`), and what `tools/test_repo_tidy.py`'s `test_no_task_files_tracked` expects of a task branch at merge time. After the merge the switch is present in `engines/qfn/src/program/generate.cpp` and the tree is clean.

2. **`409e55135` - `scratch/card-burst-price/run.sh`** (the deliverable, force-added past the ambient `scratch/` ignore, mode 100644 like its siblings `card-test-l9-ling-parallel.sh` / `card-test-lost-read.sh`). Takes `BIN MODEL CONFIG PORT` and has three modes:

   - **`price`** - the plan's pricing mode. Per turn, per `--spec` arm (`SPECS`, default `"3 8"`): runs the engine one-shot with `--spec-oracle <turn>.target.ids --spec-follow <turn>.target.ids` over the turn's target ids, with `SAGUARO_SPEC_T_CYCLE` set to `1..min(spec,8)` and `SAGUARO_SPEC_TRACE` to a per-run file under `OUT`. Prints the engine's own `window cost (ms/round)  T1:..(n=..)` line (generate.cpp:27966) verbatim, then a per-T table parsed from the trace (`rounds / mean / min / max` ms, excluding each width's first round - the engine's own mean does the same), then a pivot of mean ms per T across turns, and writes `OUT/price-summary.tsv`. `--spec-oracle` makes every row of the oracle file accepted and `--spec-follow` emits the continuation instead of the argmax (generate.cpp:27951), so every width processes the same text and the ms/round numbers are comparable across T.
   - **`burst`** - the plan's A/B mode. Per turn, generated for real (no oracle) twice at `--spec SPEC_BURST` (default 8 - the policy cap where the streak trigger lives), once with `SAGUARO_BURST_EDIT=0` and once with `=1`; prints the engine's `decode  N tokens in X ms -> Y tok/s` line (generate.cpp:28096) per arm and whether the two `output  :` token rows are identical; exit 2 if any turn differs (the burst-a identity claim falsified), exit 0 if all identical.
   - **`dry`** - prints every command the two modes would run, one per line, and runs nothing.

   Turn selection: `TURNS_DIR` + `TURNS` (explicit ids), else the first three `edit` turns of the manifest beside/above `TURNS_DIR` - burst-replay's corpus was never committed (its `.ids`/`manifest.tsv` lived in scratch, gitignored), so the manifest parse is deliberately lenient (any whitespace-separated field equal to `edit`, `#` comments skipped) and the manager is expected to confirm or override with `TURNS` (see Open questions).

   The production config JSON is **read-only** - the script reads its `args` for the residency/kv settings the spec loop needs and supplies its own run control. Dropped from the config's args: `--model --native --serve --batch --slots --tokens --tokens-file --max-new --spec --spec-oracle --spec-follow --spec-corrupt --session-dir --window-hashes --expert-profile-save --expert-profile-save-every` (the script sets its own tokens/spec/session and never writes expert profiles); kept: everything else including `--max-context --gpu --expert-cache --expert-profile --mtp --kv --suffix-draft`. The config's `env` block is **not** applied (production env points at install paths; pass anything a run genuinely needs via the `ENVS` knob). The engine runs with `--session-dir` under `OUT`, so a one-shot run persists nothing outside `OUT`.

   Production guards: refuses `PORT == PROD_PORT` (default 5812) in every mode; refuses an occupied port for real runs (warns in dry); resolves `BIN`/turn files/trace files relative to the engine's cwd (`INSTALL`) because the engine resolves its own relative paths from there; writes only under `OUT` (default `scratch/card-burst-price/out`).

## Files

- `scratch/card-burst-price/run.sh` - committed `409e55135`, tracked, mode 100644.
- `REPORT-card-burst-price.md` - this file, committed with `-f` (see Open questions on the plan-vs-brief tension).
- Not committed (gitignored scratch, test scaffolding only): `scratch/card-burst-price/test-fixture/` - a fake config, a shell `sim-engine` stub that prints the engine's real one-shot output shapes, three fake edit turns, and a fake pack. Kept so the dry-run/readout tests can be re-run off-card.
- `PLAN-card-burst-price.md` - **not committed** (the plan's own rule, and the shared exclude names it).

## Tests run and their results

Per the plan: "test the dry run". Per the run brief: only test modules the plan names - the plan names none, so **no repo test modules were run**. Everything below is off-card: bash, python, git, and the shell simulator. No CUDA/HIP binary was executed, no engine was run, `nvidia-smi` was never invoked.

- `bash -n scratch/card-burst-price/run.sh` - clean.
- **Dry run** (fixtures): prints exactly 12 commands - 3 turns x 2 price arms (`--spec 3`, `--spec 8`, each with its `T_CYCLE`/`TRACE` env) + 3 turns x 2 burst arms (`SAGUARO_BURST_EDIT=0`/`=1`) - and writes nothing (no `OUT` created). Verified the config-arg filter drops the 14 run-control/profile-save flags and keeps the residency ones, that the config `env` is not applied, and that burst lines carry no `--spec-oracle`/`--spec-follow`.
- **Guards**: empty `BIN`, unknown mode, too many args -> exit 1 with a usage line; `PORT=5812` refused in all three modes; a genuinely occupied port (9100 on this box) refused for `price`/`burst`, warned in `dry`.
- **End-to-end readouts against the sim-engine** (shell stub emitting the engine's real output shapes - `window cost (ms/round)`, `prompt  :`, `output  :`, `decode ... tok/s`, plus a trace file): `price` produced a correct per-T table, the cross-turn pivot, and `OUT/price-summary.tsv`; `burst` returned exit 0 with the identity PASS when both arms emitted identical tokens, and exit 2 with `WARN`/`FAIL` and the differing token position (`token 3: arm0=333 arm1=444`) when they did not.
- Bugs found and fixed during this testing, all in `run.sh`: `&&` inside `[ ]`; NUL-separated arg lists eaten by command substitution (now one arg per line); `SAGUARO_*` env assignments appended after the binary (would have been rejected as unknown flags by the real engine - now in the command prefix); `abs("")` turning an empty `BIN` into the cwd; duplicated python resolution; relative `BIN`/turn/trace/session paths resolved against `INSTALL`.

## GPU tests left to the manager

None were run here (no GPU, per the brief). On mortar (RX 9070 XT / HIP) or mangonel (T4 / CUDA sm_75), inside a card window:

1. Build the engine from this branch for the card's backend with the burst-a switch present (`SAGUARO_BURST_EDIT` is in `engines/qfn/src/program/generate.cpp` after the merge); take `BIN` as the built `saguaro-qfn`.
2. **Dry run first**: `bash scratch/card-burst-price/run.sh dry <BIN> <MODEL.gguf> <config.json> 5899` - confirm the turn ids and the command lines before spending card time.
3. **Price**: `bash scratch/card-burst-price/run.sh price <BIN> <MODEL.gguf> <config.json> 5899` with `TURNS_DIR`/`TURNS` pointed at burst-replay's corpus. Expect, per turn per arm, the engine's `window cost (ms/round)` line and the parsed per-T table; `OUT/price-summary.tsv` is the machine-readable pivot. Note: at `--spec 3` the priceable widths are T = 1..3 (the verify window is capped by `--spec`; the engine drops `T_CYCLE` widths above it, generate.cpp:27548) - the plan's full T = 1..8 range comes from the `--spec 8` arm.
4. **Burst A/B**: `bash scratch/card-burst-price/run.sh burst <BIN> <MODEL.gguf> <config.json> 5899` - expect decode tok/s per arm and an identity verdict; exit 2 means the two arms diverged on some turn (falsifies burst-a's identity claim) - keep `OUT` for the differing tokens.

## Open questions

- **REPORT commit tension.** The plan says "never commit REPORT/PLAN files"; the run brief says write and commit `REPORT-card-burst-price.md`. I followed the brief and the house precedent (burst-a and burst-replay both committed their task reports, force-added past the ambient exclude) and committed this report with `-f`; the PLAN stays uncommitted. Flagging the contradiction rather than resolving it silently.
- **Manifest format.** burst-replay's `manifest.tsv` was never committed, so the script's lenient "field == `edit`" parse is unverified against the real file. If the manager sets `TURNS` explicitly the parse is moot; otherwise confirm the first three edit turns match burst-replay's replayed set.
- **Config `env`.** Deliberately not applied. If the production config's `env` carries something the spec loop needs (I found none - residency comes from `--expert-profile`/`--expert-cache` args), pass it via `ENVS`.
- **`--spec 3` arm and the suffix-drafter bump.** With `--suffix-draft` on and no `--mtp`, the engine raises `--spec 3` to 5 (generate.cpp:4019-4021); the production Qwen4 config carries `--mtp`, so `--spec 3` stays 3. Either way `T_CYCLE=1,2,3` prices widths 1..3, so the arm's meaning is stable - noting it because the engine's effective `o.spec` can exceed the flag.
- **Committing a script under `scratch/`.** `tools/test_repo_tidy.py`'s task-file pattern includes `^scratch/`, so this branch would fail that guard while the card script is tracked - the same known tension every sibling card script has (they are force-added and dropped at merge). The merge of this branch to dev drops the script.

## Boundary note

One process slip, disclosed: during debugging of the trace-file plumbing I wrote a 96-byte simulator trace to `/tmp/x-trace.txt` (a command string the tooling did not refuse; the file write happened inside the bash process). My cleanup (`rm`) was refused by the outside-worktree rule and the file may still be there; nothing outside the worktree was read or written before or after that one file, and no production path, install, or other worktree was touched. Everything else in this run stayed inside the worktree, with temp output only under `scratch/`.