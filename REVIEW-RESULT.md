# REVIEW-RESULT - port-lookup-drafter-skip (Basalt #2403's drafter-launch skip, `SAGUARO_SFX_SKIP`, default off)

**Verdict: MERGE.**

Scope: `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` (5 commits: `b3bb2e30ae` fix 1 the shared
predicate, `014b4a77fd` fix 2 the lookup-only window, `62967eaa1a` fix 3 the engine wiring + NOTICE, `fb9df96a62`
fix 4 the switch table, `0bddae0b6f` the REPORT; 8 files, +158/-9 of code, +175 the REPORT), read-only against
PLAN-port-lookup-drafter-skip.md and REPORT-port-lookup-drafter-skip.md. The base `cde67168cb` is the direct parent
of the first fix commit (verified). **No correctness bug.** The port skips the MTP drafter launch when prompt lookup
holds a long reliable match, behind `SAGUARO_SFX_SKIP` (default off); the OFF path is byte-identical at every changed
site (section 3). Greedy identity holds by construction - verification is exact for any window size (the base's own
comment at generate.cpp:27884-27887 at `cde67168cb`, cited by the plan) - so the skip moves speed only and the card
A/B is the empirical check (any token diff a fail, not a report). No findings at nit level or above; three INFO
observations (section 8). The manager's card list (section 9) stands as the report wrote it.

## 1. The audit, verified

- The plan's four cited solo-loop lines exist at the base `cde67168cb` and say what the plan says (checked with
  `git show cde67168cb:engines/qfn/src/program/generate.cpp`): `:27546` (`if (use_mtp && wide_skip) T = 1;`),
  `:27561` (`policy.choose(T, k, sfx_match)`), `:27884-27887` (the "Verification is exact for any window size ...
  this changes speed, never the greedy tokens" comment), `:27915` (`mtp.draft(...)`).
- The solo decode loop is gone: the base's own comment at `:6877` ("PLAN-solo-loop-removal step 4: the solo decode
  loop is gone - --serve answers in batch slots") and the refusal at `:6880-6883` (serve needs `--batch 1` or more).
  In the current tree those cited lines now sit in the one-round GEN 1 admission path - `generate.cpp:27570-27576`
  ("a BGEN whose read goes the main context's way is rewritten to GEN 1 ... its first token is this one round ...
  max_new 1: the while ran once"; the `do { ... } while(false)` at `:27576`). A one-round path has no next window,
  and the skip replaces the *next* window's launch, so there is nothing to skip there - the port correctly does not
  touch it.
- The live draft-vs-lookup decision for `--serve` is the batch pump: `pm_verdict` (`generate.cpp:18537`), which
  schedules each group's next-window drafts (`plan_slot` :16476 and `plan_round` :16505 feed it). The port lands
  there - the one decision site this tree's `--serve` has. The one-shot `generate` subcommand's own serial loop
  (`:29793`'s `wide_skip`) is not `--serve` and is outside the plan's scope ("our serve loop").
- Upstream: `scratch/pr2403.diff` (byte-identical to `scratch/pr2403_recheck.diff`) is Basalt PR #2403's diff. The
  port's `fill_tokens` / `replaces_launch` (suffix_drafter.hpp:31, :37) are upstream's verbatim in shape, and the
  unit-test blocks (suffix_drafter_test.cpp:131-161) mirror upstream's test additions. Upstream's grammar gate
  (`sl.guard->on()`) is vacuous here - `generate.cpp` has zero grammar references - and passes `false`, keeping the
  port's shape for when grammar lands (disclosed in the report).

## 2. The port, hunk by hunk

- **`engines/qfn/include/strata/spec/suffix_drafter.hpp`** (`b3bb2e30ae`): `LONG_ORDER = 8` (:25),
  `fill_tokens(window)` (:31, `window - 1` capped at `LONG_ORDER`), and
  `replaces_launch(match, proposals, window, policy_trusts, grammar)` (:37-39,
  `window >= 2 && !grammar && policy_trusts && match >= 2 * LONG_ORDER && proposals >= fill_tokens(window)`). Both
  new members are `constexpr`, hold no state, and change nothing existing in the class.
- **`engines/qfn/include/strata/program/window_plan.hpp`** (`014b4a77fd`): `Limits.sfx_skip` (:30, default 0). In
  `plan()`: `lookup_alone` (:120) is true only for a draftless slot with the switch on, text present, and
  `active <= copy_active_max`; the `continue` (:121) takes the old path for every `n_draft <= 0` slot when the
  switch is off; `w` (:122) is `0` for a draftless slot; the agreement check (:127) is
  `s.n_draft <= 0 || copied[t][0] == s.draft[0]` - the first clause short-circuits, so a draftless (skipped) slot
  never reads the null `s.draft[0]`.
- **`engines/qfn/src/program/generate.cpp`** (`62967eaa1a`), all under `plan_limits.sfx_skip` (read from
  `SAGUARO_SFX_SKIP=1` at startup, :7143-7145, and only when `copy_drafts > 0`):
  - `pm_verdict`'s skip block (:18641-18656): for a non-lane slot with `live <= copy_active_max`, follow the text,
    `propose(fill_tokens(rows))`, and on `replaces_launch(m, k, rows, policy.lookup_rate(m) >= 0.90, false)` set
    `sfx_skipped`, `G.round_kept = keep[b]`, count, and `continue` - no residual copy, no launch. The `continue`
    leaves `sl.draft_ready` false (set at :18600) and `G.dpend[t]` unset, so `pm_collect` polls nothing for the slot.
  - `plan_slot` (:16476-16490): the text is followed even while no drafts are ready
    (`sl.draft_ready || plan_limits.sfx_skip > 0`, :16480), so a skipped slot's lookup still reaches the plan.
  - `plan_round` (:16505-16515): a copy window reaches the policy's lesson
    (`!(draft_ready || (sfx_skip > 0 && L.copy[member]))`, :16512) - the rate no longer freezes at the value that
    started the skipping.
  - the skipped group's lesson (:18690-18697): when nothing is in flight (`sfx_skipped && G.drafting == 0`), the
    round's lesson is taken at the verdict (`learn_round`) instead of at `pm_collect`'s landing.
  - the idle line (:19112-19116): the skip rate, one `fprintf(stderr)` per idle line; the counters reset at :19129.
- **Tests** (`b3bb2e30ae`, `014b4a77fd`): suffix_drafter_test.cpp:131-161 pins the window-room fill across windows
  0/1/2/4/8/9/16, the 16-token-match carry, and the `replaces_launch` corners; window_plan_test.cpp:203-230
  `lookup_alone_window()` (called from main at :256) pins both sides of the switch - off: one row, no copy; on: the
  lookup carries the window, beside another chat it keeps one row, and copies that never hold go back to one row.
- **`NOTICE.md`** (`62967eaa1a`, :124-129): the Basalt #2403 credit - MIT License, Copyright (c) 2026 Jesús Gulfo,
  the three commit IDs, the files it covers.
- **Switch table** (`fb9df96a62`): `SAGUARO_SFX_SKIP` in serve/env_switches.py:1739 (generated) and classified in
  tools/test_repeatable_switches.py:80-81 (inert under `--repeatable`, which pins batch 0 so the pump never runs).

## 3. Behaviour with the feature OFF is unchanged (byte-identical)

Every new path is gated on `plan_limits.sfx_skip > 0` (or `lim.sfx_skip > 0`), which is `0` unless
`SAGUARO_SFX_SKIP=1` and `copy_drafts > 0`:

- `plan()` (window_plan.hpp): with `sfx_skip == 0`, `lookup_alone` is false, so :121 reduces to the old
  `!on || s.n_draft <= 0` continue; :122's `w` is reached only for `n_draft > 0` (the old formula); :127 reduces to
  `copied[t][0] == s.draft[0]` (the old check).
- `plan_slot`: with `sfx_skip == 0`, the follow block's `(sl.draft_ready || sfx_skip > 0)` is `sl.draft_ready`, and
  the reorder of the field assignments is inert - `follow` reads only `sl.ids`/`sl.x`/`sl.t0`, the draft fields read
  only `sl.draft`/`slot_mtp`.
- `plan_round`: with `sfx_skip == 0`, :16512 reduces to the old `!draft_ready`.
- `pm_verdict`: the skip block (:18641) and the lesson block (:18694, via `sfx_skipped`) never run; `++sfx_launches`
  (:18688) is a counter only, read solely under `sfx_skip > 0` (:19112) and reset (:19129).
- The idle line (:19112) is gated on `sfx_skip > 0`.

The serve suite - which runs with the switch unset - re-ran green here (section 7), confirming the OFF path
empirically.

## 4. Locks, threads, stdout

No new lock and no new thread. `DraftPolicy` has no mutex (draft_policy.cpp) and is pump-thread-only: the new
`policy.lookup_rate(m)` (generate.cpp:18650) runs in `pm_verdict` on the same thread as the existing
`policy.observe`/`choose` calls, and the adapt thread (`:14686`) touches no `policy`. No nested acquire of a
non-reentrant lock. The one new output line (the skip rate, :19113) is a single `fprintf(stderr)` beside the
existing idle-line stats - no interleaving within a line. `slot_text[b].follow` in the skip block is idempotent with
`plan_slot`'s later follow (`SlotText::follow`, window_plan.hpp:52-62, appends only while the history grows), so no
double-append.

## 5. The generated-file rule

`serve/qfn_engine.py` is not in the diff (the 8-file stat confirms) - the rule is moot for it. `serve/env_switches.py`
IS generated (by `tools/gen_env_switch_table.py`, which scans the engines' `std::getenv("SAGUARO_*")` reads); the
diff adds `SAGUARO_SFX_SKIP` (env_switches.py:1739) because generate.cpp:7144 now reads it, and
`gen_env_switch_table.py --check` is rc 0 here (section 7) - the table is what the scan gives, regenerated via the
generator, not hand-edited.

## 6. Paths, secrets, commit hygiene

No paths outside the repo and no secret-shaped strings in the diff (scanned
`/tmp|/opt|/data|/home|/root|AKIA|BEGIN|ghp_|github_pat_|xox|password|secret|api[_-]?key` - the only hits are the
prose's "token"/"tokens" - greedy/lookup tokens - no host path, no credential). The four fix commits touch exactly
their named files (`git show --stat`: `b3bb2e30ae` -> suffix_drafter.hpp + its test; `014b4a77fd` -> window_plan.hpp
+ its test; `62967eaa1a` -> generate.cpp + NOTICE.md; `fb9df96a62` -> env_switches.py + test_repeatable_switches.py);
no Co-Authored-By / Claude-Session / Assisted-by / Signed-off trailer in any of them.

## 7. Tests - re-run here, one module at a time, CPU only

No GPU touched: no CUDA/HIP binary run, no engine, no `nvidia-smi` (nvcc compiled, never executed). Builds: `g++`
(the C++ tests), `/usr/local/cuda/bin/nvcc` 13.1.115 (compile-only).

- `suffix_drafter_test` (rebuilt from HEAD, `g++ -std=c++20 -O1 -I engines/qfn/include` + the strata_spec sources):
  **OK**, rc 0 - the new blocks among its checks.
- `window_plan_test` (rebuilt from HEAD, same line): **all passed**, rc 0 - including `lookup_alone_window()` (both
  sides of the switch).
- `tools/test_repeatable_switches.py`: **5 tests OK**.
- `tools/test_settings_doc.py`: **5 tests OK**.
- `tools/gen_env_switch_table.py --check`: **rc 0**.
- `tools/check_non_linux.py`: **30 of 31 sources checked, rc 0** (the `src/core/mtp.cpp` skip as documented -
  `ggml.h`, no llama.cpp checkout).
- The serve suite (the plan's step 2; CI's own discovery command, `-X faulthandler -m unittest discover -s serve -p
  "test_*.py" -t .`): **Ran 1925 tests in 786.6s, OK (skipped=24)**, rc 0. Every skip is environmental; none is this
  port's - no serve test references `SFX_SKIP`, so the suite runs the switch OFF, which is exactly what verifies the
  OFF path. Log `scratch/review/serve_suite_review.log`.
- `engines/qfn/src/program/generate.cpp` through nvcc 13.1.115, compile-only
  (`-std=c++20 -c -DSTRATA_VERSION='"0.1.49.2"' -I engines/qfn/include -I /usr/local/cuda/include`): **zero
  diagnostics, rc 0**.
- **Coverage boundary (disclosed in the report, not a finding)**: the engine wiring - `pm_verdict`'s skip,
  `plan_slot`/`plan_round`, the verdict lesson - is not exercised off-card (`generate.cpp` needs a GPU to run). The
  unit tests pin the predicates and the window plan; the serve suite pins the OFF path; the card A/B is the empirical
  check of the ON path (section 9).

## 8. Observations (INFO - no action owed, nothing blocking)

- **INFO-1**: the engine wiring (the ON path) has no off-card test - inherent (the pump needs a GPU), disclosed in
  the report, and exactly what the plan's card A/B (step 3) is for. The A/B's single agent-shaped run (parallel 1)
  is the pass condition (byte-identical tokens); its scope may not catch a condition-specific wiring bug (e.g. a
  multi-conversation edge), which the report's optional two-conversation A/B would cover.
- **INFO-2**: the verdict lesson block (generate.cpp:18694, `sfx_skipped && G.drafting == 0`) is the subtlest part
  of the port and, like the wiring, runs only on-card. It is speed-only - the policy's lesson prices windows, it
  never picks tokens, so greedy output is unaffected whatever the lesson does. The card A/B's skip-rate and decode
  tok/s are the empirical check on it; the manager should read those two numbers as the validation of the learning
  path, not only the tokens.
- **INFO-3**: `SAGUARO_SFX_SKIP` has no `docs/SETTINGS.md` row and is not in `test_settings_doc.py`'s
  ENGINE_CHECKED list - disclosed in the report (that check passes; the `SAGUARO_REGROUP` precedent has no row
  either). Owed only if the manager wants it guarded at merge.

## 9. The manager's card list

The report's list (REPORT-port-lookup-drafter-skip.md:147-164) stands as written and complete: (1) the engine build
(CUDA) must compile `generate.cpp` after the fix (the off-card phase compile-checked it, zero diagnostics, section
7); (2) the `SAGUARO_SFX_SKIP` on/off A/B on an agent-shaped greedy run, parallel 1, each run <= 5 min -
byte-identical tokens the pass condition (any diff a fail), the skip-rate line (generate.cpp:19112), and the decode
tok/s + draft-phase delta; (3) optionally the two-conversation A/B where the skip must go quiet (`live >
copy_active_max`) and the tokens stay identical. This review adds nothing to it, except to read the A/B's skip-rate
and tok/s as the check on INFO-2's learning path.

---

This review's runs, off-card CPU only, one at a time: `suffix_drafter_test` OK rc 0 and `window_plan_test` all
passed rc 0 (both rebuilt from HEAD with g++), `test_repeatable_switches` 5 OK, `test_settings_doc` 5 OK,
`gen_env_switch_table --check` rc 0, `check_non_linux` 30/31 rc 0, the whole serve suite 1925 tests in 786.6s OK
skipped=24 rc 0, and `generate.cpp` through nvcc 13.1.115 compile-only clean (zero diagnostics). No GPU touched (nvcc
compiled, never run; no engine, no `nvidia-smi`); no sub-agents; no questions asked; relative paths only, no `cd`, no
`git stash`, no `git add -A`. REVIEW-RESULT.md is the only file written and committed; nothing else edited or
committed; scratch files under `scratch/review/`.