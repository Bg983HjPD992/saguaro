# DELETIONS-FOR-KEN — the p6-names-classify deletions that change behaviour

Base: `78ceac1f6f` (p6-names-classify, reviewed `MERGE-WITH-NITS`). Sources: `REPORT-p6-names-classify.md`,
`config/names.csv` (2400 rows), the two reviewed ledgers in `tools/names_scan.py` (`DEAD_NAMES`, `BCD_NAMES`).
Every claim below was re-checked with `git grep` on this tree (the results are in the last section); the live
configs under `/opt/llm/saguaro/configs` are outside this worktree and were not read — where this doc cites a
live config's setting, the cite is this tree's own `docs/DIVERGENCE.md`.

## Counts

| what | count | note |
|---|---|---|
| names classified (`config/names.csv`) | 2400 | TUNING 2076, DEBUG 273, KEEP-SETTING 38, DEAD 9, BEHAVIOUR-CHANGING-DELETE 4 |
| deleted total (the classification's delete classes) | 13 | DEAD 9 + BEHAVIOUR-CHANGING-DELETE 4. The other classes are not deletions: DEBUG stays env, TUNING migrates to a `tuning/*.toml` row and KEEP-SETTING to a `settings.toml` key, both value-preserving (CFG-1/2) |
| behaviour-changing (the rows below) | 4 | each changes what happens for anyone who sets it today: their value silently stops applying |
| pinned to today's default = no visible change for a user who never set the name | 4 of 4 | every deletion pins the read to the code's compiled default, which equals today's unset default — MULTI_BOUNDARY 32 and SM75_Q8G_ROWS 2 exactly, CPU_PIN the auto NUMA behaviour, KDA_GRAPH the compiled on-NVIDIA default. One exception to flag: the live GLM profile sets KDA_GRAPH=0 today (DIVERGENCE §15), so pinning it to the compiled default flips the live profile to graphs ON unless the deletion pins it to 0 |
| dead (no row below) | 9 | read nowhere — deleting one changes nothing visible; its doc row goes, and for SAGUARO_OFFLINE its two writes. Re-verified below, all nine confirmed |

## saguaro-glm (the top-level `src/` tree; `CMakeLists.txt:989` — target `maya`, output `saguaro-glm`)

| name | what it did | default today | after deletion (pinned to) | who might set it |
|---|---|---|---|---|
| `SAGUARO_GLM_KDA_GRAPH` | `1` = GLM-5.3-Flash's decode layers replay as CUDA graphs (the recurrent KDA layers whole, the DSA layers' FFN side too while `SAGUARO_GLM_DSA_FFN_GRAPH` is on); `0` = direct launches. Same kernels, same arguments — the same logits bit for bit, fewer launches. Read at every call (`kda_graph_wanted()`, `src/core/glm_fast_path.cu:8642`), which is how the test switches it within one process | on in NVIDIA builds (off while `SAGUARO_GLM_DEFER_CPU` is set, which needs direct launches); off in AMD builds (`docs/SETTINGS.md:85`) | the compiled default: on in CUDA builds unless `SAGUARO_GLM_DEFER_CPU` (stays, TUNING), off in HIP builds. **Flag:** the live GLM config sets `=0` (`docs/DIVERGENCE.md:119`, §15, citing ref/live-stack-notes.md:26-27) — measured flat on T4 (14.8–16.5 tok/s both arms), exact either way; deleting the read without pinning to 0 turns the graphs ON on the live profile | docs: `docs/SETTINGS.md:85` (documented row), `docs/DIVERGENCE.md:119` (§15), `docs/FEATURES.md:463` (contract table), `docs/GLM-KDA-GRAPHS.md` (its page, `:3`), `docs/SETUP.md:384` (the `--env KEY=VALUE` example). CHANGELOG: `:1704` ("`=0` switches them off"), `:2160` (default-on note). Live GLM config (outside the worktree): `=0` per DIVERGENCE §15. Repo `configs/`: none (verified — the three configs' env blocks carry only `SAGUARO_HY4_*`/`SAGUARO_IK2_*`). tests: `tests/glm_pack_graph_test.cpp:13,15` **sets it** via `setenv`/`_putenv_s` to A/B the graphs — the upstream v1.1.72 check; deleting the read breaks the test's mechanism. tools/serve: `tools/test_settings_doc.py:56` (name list), generated `serve/env_switches.py:655`, allowlist `config/env_reads_allow.txt:1061`, help text `saguaro.py:15450` (the `--env` example) |
| `SAGUARO_GLM_CPU_PIN` | pins the CPU lane's worker pool onto physical cores. `0` = never pin (any host); `1` = pin on any Linux host even where the lane would leave fewer than 4 physical cores free for the GPUs' service threads. Unset = auto: Linux with two NUMA nodes or more — pin (the one-pool lane spread one thread a physical core, packed kept only where it measured clearly faster; a split whose parts have a pool each pinned by default); one node or Windows — never; and left to the OS when too few cores would stay free (2 x 10-core, 4 x T4: 7.1 tok/s pinned vs 16.7 not). Read at three sites: `src/core/glm_fast_path.cu:4159` (the `=0` early-out), `:4183` (the `=1` force past the rest<4 guard), `:4384` (the split's per-part decision: `env ? atoi != 0 : numa_nodes >= 2`) | Linux: on with two GPUs on a host with two NUMA nodes or more; Windows: never (`docs/SETTINGS.md:81`) | the auto behaviour: pin on Linux multi-NUMA hosts (the rest<4 guard stays, the `=1` override goes), never on Windows or one node. For a user who never set it: no visible change. **Flag (p6 REPORT):** the auto behaviour is live, so this is not a pure near-miss — deleting the read removes the only escape hatch in both directions (`=1` forces the measured-slower pinning, `=0` refuses the measured-faster one) | docs: `docs/SETTINGS.md:81` (long documented row), `docs/DIVERGENCE.md:125` (§16: 7.1 vs 16.7 tok/s; "`=1` forces it"). CHANGELOG: `:1913` (the unpinned-when-fewer-than-4-cores note, "`=1` pins all the same"), `:2054` (3+ GPU pinning, "`=0`: off"). (`:432` is `SAGUARO_GLM_CPU_PIN_1S` — a different name, TUNING, stays.) Repo `configs/`: none (verified). tests: none set it (verified). tools/serve: `tools/test_settings_doc.py:53` (name list), generated `serve/env_switches.py:592`, allowlist `config/env_reads_allow.txt:1044` |
| `SAGUARO_GLM_MULTI_BOUNDARY` | with `SAGUARO_GLM_SEQS` (multi-conversation decode): how many tokens a conversation decodes between two updates of the expert tiers (the tier-boundary cadence). One read: `src/program/generate.cpp:3267`, `env_num("SAGUARO_GLM_MULTI_BOUNDARY", 32)` | 32 (`docs/SETTINGS.md:143`) | the literal 32 — identical to today's default; no visible change for anyone who never set it. Users who set it lose the knob; the measured near-miss (`=8`: n2-n4 +4.0 % but beside -4.5 % and mean TTFT +1.5 % — FAIL, `docs/DIVERGENCE.md:129`, §16) stays warm only in the ledger | docs: `docs/SETTINGS.md:143` (the MULTI_ROOM/BOUNDARY/SPEC row, default 32), `:144` (`SAGUARO_GLM_MULTI_BOUNDARY_READ`'s row is documented against it — that name is TUNING and stays), `:159` (`CONV_SHADOW` "composes with"), `docs/DIVERGENCE.md:129`. CHANGELOG: none (verified). Repo `configs/`: none (verified). tools/: nothing sets it (only the `tools/names_scan.py` ledger). tests: none (verified) |

## saguaro-qfn (`engines/qfn/`)

| name | what it did | default today | after deletion (pinned to) | who might set it |
|---|---|---|---|---|
| `SAGUARO_SM75_Q8G_ROWS` | rows per warp (R) of the SM75 (Turing) Q8_0 GEMV row kernel — a rule of the `SAGUARO_SM75_Q8G` family (on by default on a 7.5 card, K1). Values clamp to 1/2/4; 5-8 columns cap at 2 (the 4 rows' accumulators would spill). The test/bench force path (`g_q8g_rows`, `engines/qfn/include/strata/kernels/native_mmvq.hpp:142`) overrides the env and stays. One read: `engines/qfn/src/kernels/cuda/native_mmvq.cu:3061`, `q8g_env_int("SAGUARO_SM75_Q8G_ROWS", 2)` | 2 (`docs/SETTINGS.md:2488` names it as a Q8G rule, "(2)") | the literal 2 — identical to today's default; no visible change for anyone who never set it. Users who set it lose the knob; the measured near-miss (`=4`: config-only, 77K reads -0.08 %, solo +0.61 % — no ship, `docs/DIVERGENCE.md:632`, QFN §16) stays warm only in the ledger | docs: `docs/SETTINGS.md:2488` (named in the Q8G row), `docs/DIVERGENCE.md:632` (QFN §16). Source comments: `engines/qfn/src/kernels/cuda/native_mmvq.cu:3018` (`g_q8g_rows`), `engines/qfn/include/strata/kernels/native_mmvq.hpp:142`. CHANGELOG: none (verified). Repo `configs/`: none (verified). tools/: `tools/test_repeatable_switches.py:657` lists it in NEUTRAL — data, not a read; **deleting the read makes that entry stale and `test_neutral_has_nothing_stale` fails until it is removed there.** tests: none set it (verified) |

## The DEAD 9 (no row above — read nowhere; re-verified with git grep, all confirmed)

Deleting a DEAD name changes nothing visible (nothing reads it); the deletion is its doc row and, for
`SAGUARO_OFFLINE`, its two writes. House precedent: `docs/FEATURES.md:348-349` ("Dropped settings ... droppable
at the next edit") and `docs/TUNING.md:212-213` ("Dead switches").

| name | what the tree carries today (re-verified) | flag for the deletion |
|---|---|---|
| `SAGUARO_ALLOWED_HOSTS` | zero code occurrences; `docs/SETTINGS.md:2430` and `docs/FEATURES.md:346` still describe it | the doc rows go; the config's `allowed_hosts` key (SETTINGS.md names it the same thing) is a separate, live surface — check before touching that text |
| `SAGUARO_DROP_CACHE_ON_EXIT` | read nowhere, but `engines/qfn/src/core/expert_source.cpp:171` prints a stale hint telling the user to set it, and `engines/qfn/tests/core/file_expert_source_test.cpp:596` substring-checks that hint; `docs/SETTINGS.md:2461`, `docs/FEATURES.md:341` | the deletion must fix the hint and the test, not just drop the doc rows |
| `SAGUARO_KEEP_EMPTY_TURNS` | zero code occurrences; `docs/SETTINGS.md:2453` | doc row goes |
| `SAGUARO_NO_PRESET` | zero code occurrences; `docs/SETTINGS.md:2463` ("the tuning worker sets it") and `docs/TUNING.md:210-211` (launcher/server names, never set by hand) | no tuning worker in this tree sets it (verified) — the docs describe a writer that is not here; the doc rows go |
| `SAGUARO_OFFLINE` | **set, read nowhere**: `engines/qfn/strata_control/offline.py:60` (the `OFFLINE_ENV` dict — "the third tells tools that ask that they are offline") and `serve/qfn_engine.py:4584` (the ImportError fallback) write it into the engine's env; nothing in the tree reads it; `docs/SETTINGS.md:2464`, `docs/FEATURES.md:342` | the two writes are the deletion's other half. Open question: the writes may be a signal to tools outside this tree ("tells tools that ask") — the tree cannot rule external consumers out; decide whether to keep the write as a marker or delete it with the name |
| `SAGUARO_OWNER_ATTEST_KEY` | zero code occurrences; `docs/SETTINGS.md:2466`, `docs/FEATURES.md:343` | doc rows go |
| `SAGUARO_REPLICA_START` | zero code occurrences; `docs/SETTINGS.md:2462` and `docs/FEATURES.md:276` still offer `=serial` as the remedy for cards that fail a simultaneous start | the docs present it as a live user-facing remedy; the doc rows go (the `"replicas"` config key itself is a separate surface) |
| `SAGUARO_REPLY_REUSE` | zero code occurrences; `docs/SETTINGS.md:2451` and `docs/FEATURES.md:235` still describe the feature under this name | the feature text describes behaviour no code in this tree carries under this name; the doc rows go |
| `SAGUARO_TELEMETRY_KEY` | zero code occurrences; `docs/SETTINGS.md:2465` ("the config's `telemetry_read_key` is the same"), `docs/FEATURES.md:343` | doc rows go; the config key is a separate, live surface |

## The verification (git grep on this tree, HEAD `78ceac1f6f`)

- **The 4 read sites are the only reads.** `SAGUARO_GLM_KDA_GRAPH` at `src/core/glm_fast_path.cu:8642`;
  `SAGUARO_GLM_CPU_PIN` at `:4159/:4183/:4384`; `SAGUARO_GLM_MULTI_BOUNDARY` at `src/program/generate.cpp:3267`;
  `SAGUARO_SM75_Q8G_ROWS` at `engines/qfn/src/kernels/cuda/native_mmvq.cu:3061` — matches the CSV's where_read
  column, site for site. No other code occurrence of any of the four.
- **No repo config sets any of the 4.** The `configs/*.json` env blocks carry only the 13 KEEP-SETTING names
  (`SAGUARO_HY4_*`, `SAGUARO_IK2_*`); the only config that sets one of the 4 is the live GLM config outside the
  worktree (`=0` for KDA_GRAPH, per `docs/DIVERGENCE.md:119`).
- **Nothing under `tools/`, `bench/`, `serve/` or `saguaro.py` sets any of the 4** — the occurrences there are
  name lists (`tools/test_settings_doc.py`, `tools/test_repeatable_switches.py`'s NEUTRAL data), the generated
  switch table (`serve/env_switches.py`), the allowlist (`config/env_reads_allow.txt`), help text
  (`saguaro.py:15450`) and the ledgers (`tools/names_scan.py`). The one exception is the test above:
  `tests/glm_pack_graph_test.cpp` sets `SAGUARO_GLM_KDA_GRAPH`.
- **CHANGELOG mentions:** KDA_GRAPH `:1704`, `:2160`; CPU_PIN `:1913`, `:2054`; MULTI_BOUNDARY and
  SM75_Q8G_ROWS: none.
- **The DEAD 9:** re-grepped name by name (whole tree, past the CSV and the scratch): the seven "zero code
  occurrences" names appear only in docs, the ledger tool and the review files; `SAGUARO_DROP_CACHE_ON_EXIT`
  only in the stale hint + its test's substring check + docs; `SAGUARO_OFFLINE` only in its two writes + docs.
  None is read anywhere. Nothing to flag as "actually read" — the p6 REPORT's claims all hold.

## Follow-ups the deletions carry (noted here so Ken sees them with the rows)

1. `config/env_reads_allow.txt` pairs for KDA_GRAPH (`:1061`) and CPU_PIN (`:1044`) go with their reads
   (`tools/check_env_ban.py --write` drops stale pairs); `serve/env_switches.py` regenerates
   (`tools/gen_env_switch_table.py`; `serve/test_legacy_env_warn.py` fails while it is stale).
2. MULTI_BOUNDARY and Q8G_ROWS are read through env helpers (`env_num` / `q8g_env_int`), which neither
   `check_env_ban`'s shapes nor `gen_env_switch_table`'s two shapes see — so there is nothing to remove in the
   allowlist or the switch table for those two (the same helper blind spot the p6 inventory's R4/R5 shapes fixed
   in its own scanner).
3. `tools/test_repeatable_switches.py`'s NEUTRAL entry for `SAGUARO_SM75_Q8G_ROWS` (`:657`) becomes stale —
   `test_neutral_has_nothing_stale` fails until it is removed.
4. `tests/glm_pack_graph_test.cpp`'s setenv mechanism breaks with the KDA_GRAPH read — the test (upstream's
   v1.1.72 check: 192 logit rows bit for bit, the same greedy tokens on and off) needs a rework decision.
5. Doc rows to drop with the four: `docs/SETTINGS.md` (all four), `docs/FEATURES.md:463` (KDA_GRAPH),
   `docs/GLM-KDA-GRAPHS.md` (KDA_GRAPH's page), `docs/SETUP.md:384` + `saguaro.py:15450` (the `--env` example
   names KDA_GRAPH — swap in a name that stays). The DIVERGENCE.md cites are a historical ledger — they stay.