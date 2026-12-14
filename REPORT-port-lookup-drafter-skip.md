# REPORT-port-lookup-drafter-skip

**Plan:** `PLAN-port-lookup-drafter-skip.md` (shortlist-138 item 5; base `saguaro/q1-rel-137`, v1.3.7-rc7,
`cde67168cb`).  Code-only.  **Branch:** `saguaro/q1-port-lookup-drafter-skip`.
**Commits:** `b3bb2e30ae` (fix 1: the shared predicate), `014b4a77fd` (fix 2: the lookup-only window),
`62967eaa1a` (fix 3: the engine wiring + NOTICE), `fb9df96a62` (fix 4: the switch table). 8 files, +158/-9.

## What it is

Skip the MTP drafter launch when prompt lookup holds a long reliable match, without freezing the policy -
the port of Basalt PR #2403's three commits ("serve: prompt lookup skips the drafter launch without freezing
the policy", jesdga95/basalt, merged; commits `269f5f2154`, `c762ada1d3`, `0f76aa5c8a` - the three IDs the
NOTICE entry cites, re-verified with `gh pr view 2403` during this run).  The three commits' shape:

1. the fill test is the window's own room (`SuffixDrafter::fill_tokens`: window - 1, capped at LONG_ORDER -
   a proposal never holds more than window - 1, so a fixed LONG_ORDER test could never pass in a window of 8),
2. `observe()` moves out of the drafting guard (a 93% skip rate froze the lookup rate at the value that
   started the skipping, and a bad decision could never be unlearned),
3. the decision moves into `replaces_launch()` (match floor 2xLONG_ORDER, the fill, the policy's trust, and
   the grammar gate - a grammar-on request never skips).

New behaviour is behind `SAGUARO_SFX_SKIP` (default off; needs `--suffix-draft`'s copy drafts to carry the
window, default 3, so the copy side is on out of the box).

## The audit (the plan's cited lines vs. our tree)

The plan cites the solo loop's decision sites (generate.cpp `:27546` wide_skip's `T = 1`, `:27561` the
policy's `choose`, `:27881-27890` the exactness comment, `:27915` the end-of-round `mtp.draft`).  Verified
against the base commit `cde67168cb`: all four exist and say what the plan says.  But the audit found the
solo decode loop is already gone (PLAN-solo-loop-removal step 4, the base's own comment at :6877): those
lines now run one round per GEN 1 request, and the live draft-vs-lookup decision for `--serve` is the batch
pump - `pm_verdict` (generate.cpp:18537, called at :18850) schedules each group's next-window drafts,
`plan_slot` (:16473) and `plan_round` (:16504) feed the window plan and the policy's lesson.  The port
lands there - the one decision site this tree has (upstream had two: `batch_round.cpp`'s
`slot_window_accept` and `session_engine.cpp`'s `draft_next`; ours is the pump alone).

## What changed

**`engines/qfn/include/strata/spec/suffix_drafter.hpp`** (`b3bb2e30ae`): `LONG_ORDER`, `fill_tokens(window)`
and `replaces_launch(match, proposals, window, policy_trusts, grammar)` - upstream's shared predicate
verbatim in shape (the grammar gate's comment notes this tree has no grammar-carrying requests; the gate
keeps the port's shape - see "Adaptations" below).

**`engines/qfn/src/spec/suffix_drafter_test.cpp`** (`b3bb2e30ae`): the unit tests pin both across windows
0/1/2/4/8/9/16 - the window-8 carries 7 proposals behind a 16-token match (the fixed LONG_ORDER test could
not pass there), the match floor, the fill, the distrust and the grammar corners.

**`engines/qfn/include/strata/program/window_plan.hpp`** (`014b4a77fd`): `Limits.sfx_skip` (default 0).  A
slot whose drafter launch the lookup skipped has no neural drafts, but with the switch on its text still
proposes and the policy decides the window with no MTP window to weigh it against (the agreement check
`copied[t][0] == s.draft[0]` needs a draft to disagree with - a skipped launch has none, so the check is
skipped there, as upstream's wide-skip rounds' were).  The switch off, a slot without drafts keeps its
token's row alone, byte-identical (the `continue` takes the old path for every `n_draft <= 0` slot).

**`engines/qfn/tests/program/window_plan_test.cpp`** (`014b4a77fd`): `lookup_alone_window()` pins both
sides of the switch - off: one row, no copy; on: the lookup carries the window (`P.copy[0]`, the copied
tokens, the match), beside another chat it keeps one row, and copies that never hold go back to the
one-row window (the policy learns and unlearns).

**`engines/qfn/src/program/generate.cpp`** (`62967eaa1a`), the wiring, all under `plan_limits.sfx_skip`
(read from `SAGUARO_SFX_SKIP=1` at startup, :7138):

- `pm_verdict` (:18637): a slot's next-window launch is skipped when its lookup holds a long reliable match
  - `slot_text.follow` at the new tail, `propose(fill_tokens(rows))`, `replaces_launch(m, k, rows,
  lookup_rate(m) >= 0.90, false)`; the skip takes no residual copy and no launch (`continue`), keeps the
  round's `keep[b]`, and counts.  The window is carried by the lookup (`window_plan`'s `sfx_skip`).
- `plan_slot` (:16476): the text is followed even while no drafts are ready (a skipped launch leaves the
  slot draftless; the lookup must still reach the plan), switch-gated.
- `plan_round` (:16507): a copy window reaches the policy's lesson (`!(draft_ready || (sfx_skip && L.copy))`
  - the rate no longer freezes at the value that started the skipping; upstream fix 3's own move).
- the skipped group's lesson (:18694): when the group has nothing in flight (`G.drafting == 0`), the round's
  lesson is taken at the verdict (`learn_round`) instead of at `pm_collect`'s landing - upstream's
  observe-outside-the-guard.  With another launch in flight, `pm_collect` takes it at landing as usual (the
  policy's lesson is speed-only: it prices windows, it never picks tokens - see the greedy argument).
- the idle line (:19112): `saguaro batch (pipelined): SAGUARO_SFX_SKIP: X of Y drafter launches skipped by
  prompt lookup (Z%)` - the skip rate the plan's step 4 asks for (upstream's per-skip `K` draft-log line has
  no home here: this tree has no `--draft-log`; the rate line is the adaptation).

**`NOTICE.md`** (`62967eaa1a`): the Basalt credit - MIT License, Copyright (c) 2026 Jesús Gulfo, the three
commit IDs (re-verified above), the files it covers.

**`serve/env_switches.py`, `tools/test_repeatable_switches.py`** (`fb9df96a62`): `SAGUARO_SFX_SKIP` in the
generated switch table (regenerated with `tools/gen_env_switch_table.py`, `--check` clean) and classified in
the repeatable review list: inert under `--repeatable` (the mode pins batch 0, so no batch slots exist and
the pump that reads it never runs).

## Adaptations (upstream -> this tree), disclosed

- One decision site instead of two: the pump's `pm_verdict` alone (the solo loop is gone; the GEN 1 path
  the plan's lines point at runs one round per request and never reaches the next-window scheduling).
- The grammar gate is vacuous here: `generate.cpp` has zero grammar references (no grammar-carrying
  requests exist in this tree), so the gate passes `false` - never blocking, keeping upstream's shape for
  when grammar lands.
- The skip rate reports on the idle line (this tree has no `--draft-log` for upstream's `K` lines).
- `SAGUARO_SFX_SKIP`, like the sibling batch-pump switches (`SAGUARO_REGROUP`, `SAGUARO_BATCH_MTP`'s
  engine half), is not on `docs/SETTINGS.md` and not in `tools/test_settings_doc.py`'s ENGINE_CHECKED list
  (that check passes - it guards only serve/saguaro.py-read settings plus the checked list); the manager may
  want a row when merging, following the `SAGUARO_DF2_FASTDRAFT` precedent (the DFlash2 copy-ahead skip,
  the same idea on the other drafter).

## The greedy argument (by construction)

Verification is exact for any window size - the base tree's own comment (generate.cpp `:27884-27887` at
`cde67168cb`, cited by the plan): "Verification is exact for any window size (docs/design/burst-b.md 5), so
this changes speed, never the greedy tokens".  The lookup's proposals are point masses past the match tail
(`engines/qfn/include/strata/core/verify.hpp:180`, `strata/kernels/sampler.hpp:79` - the plan's "the suffix
window is a point mass keeping the exact-match rule"), so a lookup-carried window verifies to the same tokens
an MTP window would.  The skip moves which mechanism carries the round, never what the verifier commits.
The card A/B below is the empirical check (any token diff is a fail, not a report).

## Tests + results (off-card, CPU only, one module at a time)

No GPU touched: no engine run, no CUDA/HIP test binary, no `nvidia-smi`.  Builds: `g++` 14.2.0 (the C++
tests), `/usr/local/cuda/bin/nvcc` 13.1.115 (the syntax check; compile only, nothing run).

- `suffix_drafter_test` (rebuilt from HEAD, `g++ -std=c++20 -O1 -I engines/qfn/include` + the strata_spec
  sources): **OK**, rc 0 - the new blocks among its checks (the window-room fill across windows 0/1/2/4/8/9/16,
  the 16-token-match carry, the `replaces_launch` corners).
- `window_plan_test` (rebuilt from HEAD, same line): **all passed**, rc 0 - including the new
  `lookup_alone_window()` (both sides of the switch).
- `tools/test_repeatable_switches.py`: **5 tests OK** (the new switch classified; the lists' freshness).
- The serve suite (the plan's step 2; CI's own discovery command, `unittest discover -s serve -p "test_*.py"
  -t .`, faulthandler as CI runs it): **Ran 1925 tests in 762.2s, OK (skipped=24)**, rc 0.  Every skip is
  environmental (missing pack tokenizers, no OpenAI SDK, Windows-only jobs) - none is this port's.  The log
  is `scratch/serve_suite.log`.  `serve.test_legacy_env_warn` (the generated-table guard) ran inside it, ok.
- `tools/gen_env_switch_table.py --check`: rc 0 (the table is what the scan gives).
- `tools/test_settings_doc.py`: 5 tests OK (the settings-doc guard; run as a touched-module consistency
  check - see "Adaptations" for the SETTINGS.md note).
- `engines/qfn/src/program/generate.cpp` through nvcc 13.1.115, compile-only (`-std=c++20 -c`, the
  `-fsyntax-only` equivalent - nvcc has no such flag; nothing linked, nothing run):
  `-DSTRATA_VERSION='"0.1.49.2"' -I engines/qfn/include -I /usr/local/cuda/include` - **zero diagnostics,
  rc 0** (the first attempt without `STRATA_VERSION` failed on that define alone; the CMake target adds it).
- `tools/check_non_linux.py`: **30 of 31 sources checked, rc 0** (the Linux and non-Linux worlds compile and
  define the same strata:: symbols); 1 skipped as documented - `src/core/mtp.cpp` includes `ggml.h` and the
  worktree has no llama.cpp checkout (`--ggml-dir` not settable from here).

## Open questions

- The full engine build (nvcc device passes, the .cu kernels, the link) was not run off-card - the house
  precedent leaves it to the card box; `generate.cpp` is compile-clean here (above), the rest of the engine
  is untouched by the port.
- The skip rate and the tok/s delta (the plan's step 4) are card measurements; the idle line reports the
  rate, the A/B below measures the delta.
- `SAGUARO_SFX_SKIP`'s SETTINGS.md row is owed only if the manager wants it guarded (ENGINE_CHECKED); the
  check passes without it today (precedent: `SAGUARO_REGROUP` has no row either).

## Manager GPU list (mangonel; each run <= 5 min)

1. **Engine build (CUDA):** configure + build the `strata` target (the off-card phase compile-checked
   `generate.cpp` only; the device passes and the link are the card box's).
2. **The A/B (the plan's steps 3-4):** the setup-written Qwen4 config with its MTP (`--mtp` + `--spec >= 2`;
   `--suffix-draft` defaults to 3, on) and `parallel` 1 - the skip fires only with at most one live
   conversation (`copy_active_max` = 1), the agent shape the plan targets.  `serve/server.py` on a spare
   port, twice, identical agent-shaped greedy requests (temperature 0) each run: a long prompt carrying a
   repeated tool-call transcript (the tool gaps the lookup matches) whose answer continues the pattern -
   run A with `SAGUARO_SFX_SKIP` unset, run B with `SAGUARO_SFX_SKIP=1`.  Report, per run and as a delta:
   - **the tokens**: byte-identical between A and B is the pass condition; **any token diff is a fail, not
     a report** (the greedy argument above says it cannot happen);
   - **the skip rate**: the `saguaro batch (pipelined): SAGUARO_SFX_SKIP: X of Y drafter launches skipped by
     prompt lookup (Z%)` line (B only; generate.cpp:19112) - Basalt reached 87-93% on lookup-heavy traffic;
   - **decode tok/s** and the draft-phase time: the engine's batch stats lines (`ms/window: launch to picks`,
     the draft ms per launch) at the same cadence in both runs.
3. **Optionally:** the same A/B under a second concurrent conversation (the skip must go quiet - `live >
   copy_active_max` - and the tokens stay identical to a switch-off run).

## Notes

Off-card only: no engine run, no card test, no `nvidia-smi`, no CUDA/HIP binary run (nvcc compiled, never
executed).  Stayed inside the worktree; scratch files (`scratch/bin/*` test binaries, `scratch/serve_suite.log`,
`scratch/pr2403*.diff`) under `scratch/`.  Relative paths only; no `cd`, no `git stash`, no `git add -A`;
one commit for this report, force-added past the shared `info/exclude` (`REPORT-*.md`, the entry pre-names
this file) the house way.  `serve/qfn_engine.py` untouched (no re-extraction owed; the generated-file rule
moot - `serve/env_switches.py` is generated by `tools/gen_env_switch_table.py` and was regenerated with it,
`--check` clean).  The four fix commits were made per part; this report is the only file committed beyond
them.  No attribution trailers.  No sub-agents; no questions asked.