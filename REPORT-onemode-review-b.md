# onemode-review-b: the planning rule, the suffix drafter, the server and the tests

Review only; no engine or server code was changed. Range reviewed: `v1.3.6-rc1..13977dc7af`
(branch `saguaro/q1-onemode-rc`), the six commits `a991178f28`, `7e280046c8`, `b59656b993`,
`98a0e37e52`, `40cee0cba9` and the merge `13977dc7af`.

## What changed in the range

- **One rule plans every decode window** (`b59656b993`): `engines/qfn/include/strata/program/window_plan.hpp`
  decides each window's rows from how many conversations decode, the rows free, the context left and each
  slot's own drafts and text. A lone slot verifies the drafts that clear `--spec-min-p` or a copy of earlier
  text; beside others the rows are shared out; above `SAGUARO_PIPED_MTP_MAX` none drafts. The server's
  solo-vs-slot split is retired: every conversation runs in a batch slot from its first token.
- **A lone slot's window takes the solo window's launches** (`7e280046c8`) and **verifies only the drafts above
  `--spec-min-p`, its commit overlapping the draft** (`a991178f28`).
- **A conversation that moves into a slot is saved when its answer ends** (`98a0e37e52`).
- **One slow window no longer prices a copy size out** (`40cee0cba9`): the draft policy measures a size three
  times (`kProbes`) before its cost can veto it, and re-measures a size that is stale (`kStaleRounds = 300`).
- **Settings removed**: `SAGUARO_SOLO_IN_PLACE` and `SAGUARO_PARALLEL_SOLO` are gone (server reads, the
  `docs/SETTINGS.md` rows and the `tools/test_settings_doc.py` / `tools/test_repeatable_switches.py` entries).

## Files reviewed

- `engines/qfn/include/strata/program/window_plan.hpp` (the planning rule, `SlotText::follow`, `accepted`)
- `engines/qfn/include/strata/program/fast_lane.hpp`, `batch_groups.hpp`
- `engines/qfn/src/spec/suffix_drafter.cpp` + `include/strata/spec/suffix_drafter.hpp`
- `engines/qfn/src/spec/draft_policy.cpp` + `include/strata/spec/draft_policy.hpp` (the learning change)
- `serve/qfn_engine.py` (slot lifecycle: admission, fallback, cancel, disconnect, finally)
- `engines/qfn/tests/program/window_plan_test.cpp`, `src/spec/draft_policy_test.cpp`,
  `src/program/batch_groups_test.cpp`, `src/program/fast_lane_test.cpp`, `src/spec/suffix_drafter_test.cpp`
- `docs/SETTINGS.md`, `docs/FEATURES.md`, `CHANGELOG.md`, `tools/test_settings_doc.py`,
  `tools/test_repeatable_switches.py`

## Tests run and results

CPU-only build configured in `scratch/build-review` (`-DSAGUARO_BUILD_TESTS=ON -DSAGUARO_ENABLE_CUDA=OFF`,
`project(strata ... LANGUAGES CXX)`; `strata_spec` is the CPU-only speculation library). The five named
modules were built and run one at a time; all pass:

| module | result |
|---|---|
| `window_plan_test` | all passed |
| `draft_policy_test` | PASS (incl. "one cold window does not price the full copy out", "a stale wide size is tried again within a few hundred rounds") |
| `batch_groups_test` | all passed |
| `fast_lane_test` | all passed |
| `suffix_drafter_test` | OK |

No GPU code was run. The card runs (decode tok/s, the 2-chat and 60K-read shapes, the `-13 %` at 111K/29K
per-window profiling) are left to the release manager.

## Findings

Ranked BLOCKS RELEASE / SHOULD FIX / MINOR. No style remarks.

### BLOCKS RELEASE

None.

### SHOULD FIX

None.

### MINOR

1. **`window_plan_test.cpp` does not exercise an edited message** (check 2).
   `engines/qfn/tests/program/window_plan_test.cpp:161` (`state_across_chats`) covers the next turn
   (`:177`), another conversation in the slot (`:181`) and a turn taken back (`:184`), but not a message
   edited mid-conversation. The rule itself is right — `SlotText::follow`
   (`window_plan.hpp:51`) resets the index on a new `request` unless the old text is a prefix of the new
   (`std::equal`, `:54`), and an edit arrives as a new request, so the index is rebuilt from the edited text —
   but no test pins that shape, so a future change to the prefix check could regress it silently. Checked by
   reading `follow()` against the test's cases.

2. **A width measured slow three times stays priced out for up to `kStaleRounds` (300) rounds** (check 3).
   `engines/qfn/src/spec/draft_policy.cpp:149` (`learned_cost`) uses `min(known, ms)` only while
   `cost_n < kProbes` or `stale(t)`; from the third sample on it is the EMA (`:153`). `choose()` re-probes a
   full size only when `cost_n_[bk_][t_full] < kProbes || stale(t_full)` (`:235`, `:240`), and `stale()` needs
   `rounds_ - last_ > 300` (`:205`). So a width whose first three samples were slow (experts still reaching the
   GPU, a prompt's cache refill) is not re-measured until ~300 rounds pass, even if the cause is gone; until
   then that width is simply not chosen (other widths still are, and verification keeps the output correct, so
   only that width's speed is at stake). This is the intended stability trade-off and the two new tests cover
   the cold-window and stale-retry shapes; noted so the 300-round recovery window is on record. Checked by
   reading `learned_cost`/`choose`/`stale` and the `draft_policy_test` cases.

## What I checked and found right (one line each)

- **Check 1 — rows never exceed the window / context / max_tokens**: `plan()` clamps `count` to `kMaxRows`
  (`window_plan.hpp:102`), `max_rows = min(lim.rows, kMaxRows)` (`:101`), the layout loop stops at
  `P.S >= max_rows` (`:146`), prompt rows are clamped to `max_context - p - 1` (`:111`) and draft rows to
  `min(left - 1, max_context - p - 2)` (`:115`); `accepted()` re-checks `produced + k + 1 <= max_new` and
  `p + k + 2 <= max_context` (`:166`).
- **Check 1 — stop token inside accepted drafts**: `accepted()` stops at `!eos[k - 1]` (`window_plan.hpp:166`),
  so an end-of-turn pick is never accepted as a continuation; `window_plan_test.cpp:209` pins it.
- **Check 1 — sampling with copied text and drafts**: `window_plan.hpp` is pure planning (no GPU, no env read,
  `:8`); it allocates rows only. Temperature / penalties / seed are applied by the verify step on the target's
  picks, so a copy or MTP draft is only ever a proposal and the answer stays the target's — the plan's own
  contract (`:5-6`).
- **Check 1 — 1 to 8 slots, a slot reading its prompt beside others**: `count` clamped to 8 (`:102`); prompt
  slots take budget first (`:129-133`) then drafts share the rest in turn (`:134-142`);
  `window_plan_test.cpp:104` ("beside a chat: the chat keeps its token's row") and `:73` ("eight chats: one row
  each") pin it.
- **Check 2 — suffix drafter per-slot text**: `SlotText::follow` grows within one request and, on a new
  request, keeps the index only while the old text is a prefix (`window_plan.hpp:53-54`); `sl.t0` is reset at
  admission so rewind / edit / takeover arrive as a new request and rebuild the index. `SuffixDrafter::reserve`
  (`suffix_drafter.cpp:52`) grows the table to `>= 2x` tokens and rehashes, and `append` calls it (`:64`), so a
  long history cannot overflow the index; the constructor floors the table at 1024 (`:20`).
- **Check 3 — the policy can still learn a width**: `choose()` tries a full size that is unmeasured
  (`cost_n < kProbes`) or stale when a confident lookup (`q >= 0.85`) would use it (`draft_policy.cpp:235`,
  `:240`), so a never-measured width is not starved; `keep_draft` does the same for chain widths (`:344`,
  `:351`).
- **Check 4 — cancel / disconnect / full slot set / fallback release slot and queue place**: the fallback frees
  the slot and drops its claim before handing to the solo leg (`qfn_engine.py:2441-2445`); the `finally` block
  releases in all three branches — `bdone_in` (`:2555-2558`), `slot`/`queued` via `_release_slot_when_done`
  (`:2570`, which BSTOPs and frees at BDONE, `:1938`), else direct (`:2585-2588`) — plus the reserved slot
  (`:2540-2544`) and the `admitting` queue count (`:2537-2539`, decremented on pick at `:2278-2280`); a cancel
  while waiting returns into that `finally` (`:2303-2304`).
- **Check 5 — removed settings**: no code reads `SAGUARO_SOLO_IN_PLACE` / `SAGUARO_PARALLEL_SOLO` (0 matches in
  `generate.cpp`, `server.py`, `qfn_engine.py`); `docs/SETTINGS.md`, `tools/test_settings_doc.py` and
  `tools/test_repeatable_switches.py` no longer name them. The only remaining mentions are the retirement /
  history notes — `CHANGELOG.md:110` (the 1.3.6 removal line), `CHANGELOG.md:129` (the 1.3.5 record) and
  `docs/FEATURES.md:234` (retired-with-the-split) — which record the change rather than present the settings as
  live. An old config that sets one still starts: these are `SAGUARO_*` environment variables read via
  `os.environ.get(...)` with defaults, and no startup path validates or rejects an unrecognised `SAGUARO_*`
  variable (the config validators in `serve/models.py:669` and `serve/server.py:11384` cover the model
  `settings` and `sampling` blocks, not env vars), so a stale value is simply ignored.

## Open questions

- The `draft_policy_test` "burst" / "bet" corpora commit the same tokens on vs off; the card-level identity of
  the new one-rule windows against rc1's solo loop (greedy tokens, decode tok/s) is for the manager's card run.
- Whether the 300-round `kStaleRounds` recovery window (MINOR 2) is acceptable in production, or whether a
  shorter stale bound would be preferable, is a tuning call for the release manager.