# REPORT-port-strata-c1-drafting.md - C1 structured-output drafting: host draft sources beside the MTP chain

Port of Strata `de8d8c508` ("q4lite + spec: C1 structured-output drafting, opt-in"), the top-10 item 8 of
REPORT-up-strata-1207 (recovered from this repo's git history, `14085eb51` - the survey's own commit - into
`scratch/port-strata-c1-drafting/REPORT-up-strata-1207.md`; the plan's cited `/data/llm/saguaro-q1-up-strata-1207/`
is outside the worktree and was NOT opened). The commit itself is in the local object store; its diff was read
from there into `scratch/port-strata-c1-drafting/de8d8c508.diff`. No network operation.

The item is a plain **PORT** (not marked evaluate/conditional), so the plan's stop-rule does not bind - but the
report's own gap analysis ("Our SuffixDrafter is the lookup-chain drafter (suffix_drafter.hpp:1, --lookup-chain at
:33) - the consensus/numeric sources and the MTP tail refresh are the gap") was verified piece by piece against
this tree before porting, and the survey's structural fact governs the rest: "Strata's current Qwen4 engine is
engine/src/q4lite ... a different codebase from our engines/qfn ... so a q4lite commit/PR is a re-implementation
onto QFN, not a patch that applies."

## 1. The piece-by-piece verdict

| Upstream piece | Verdict here | Evidence |
|---|---|---|
| SuffixDrafter `set_consensus` / `set_numeric` / `numeric_progression_draft` / `configure_from_env` / `last_source` (engine/include/strata/spec/suffix_drafter.hpp, engine/src/spec/suffix_drafter.cpp) | **PORTED** (the report's named gap) - the two files' bases here were byte-identical to upstream's pre-change versions, so the port is upstream's post-change text; the one disclosed adaptation is the env names `STRATA_SUFFIX_CONS` / `STRATA_SUFFIX_DIGIT0` -> `SAGUARO_SUFFIX_CONS` / `SAGUARO_SUFFIX_DIGIT0` (the 1.3.x read-only-SAGUARO rule, e0965aea1; `rename_upstream.py --check` CHECK OK) | commit 4f1b3e801; fidelity diff-verified (below) |
| generate.cpp `sfx.configure_from_env()` at the drafter construction sites | **PORTED** - both of this tree's sites (the serve loop, generate.cpp:14579; the batch loop, :27583); upstream's third site (the pipelined lookup's `slot_sfx`) has no counterpart here | commit 4f1b3e801 |
| `tools/bench/c1json` (the seeded C1 benchmark: 7 kinds x 1K/8K prompts, the protocol driver, the summarizer) | **PORTED** at `bench/c1json/` (this tree's bench convention - bench/hy4 is the sibling): driver + generator + summarizer + the 15 prompt files byte-identical (diff-verified); the README is the one adapted file (origin named, the example rewritten for saguaro-qfn, the SPEC-line and simulator differences said) | commit 3d765fb03 |
| docs/SETTINGS.md rows for the two switches | **PORTED** (renamed): the Qwen3.8-Flash-Next (saguaro-qfn) section gains the two rows beside `SAGUARO_BATCH_MTP`; both join `test_settings_doc.py`'s ENGINE_CHECKED Qwen section (the a8108581a basinkv pattern) | commit ef3b5b013 |
| `--mtp-tail T` (refresh only the last T kept MTP rows; q4_mtp.cu's `set_tail`/`tail_prep`/`gref_t`, the SpecDecoder's tail branch) | **NOT APPLICABLE as a new mechanism** - the audit in section 3 | - |
| `--lookup N` / `--lookup-cons N` / `--lookup-max-t T` / `--num-draft DIGIT0` (q4_draft.hpp's LookupCfg/HostDrafter, q4_main.cpp's flags) | **ALREADY-HAVE in substance** - this tree's host-draft-sources-beside-the-MTP-chain architecture is `--lookup-chain` (+ `--lookup-chain-min`, generate.cpp:964-968/:3449-3450, PromptLookupSource + propose_from_sources, strata/spec/draft_source.hpp); the consensus/numeric sources flow through `SuffixDrafter::propose` that both the `--suffix-draft` (generate.cpp:25556) and `--lookup-chain` (generate.cpp:25568) paths call, so no HostDrafter wrapper is needed and none was landed (it would be dead code here) | - |
| `--spec` up to 8 drafts (q4lite's spec_init K 1..3 -> 1..8, the 40-int report) | **ALREADY-HAVE** - `kVerifyMaxT = 8` (engines/qfn/include/strata/kernels/verify_kernels.hpp:21); the verify window and its row arrays are this tree's own | - |
| `--mtp-conf TAU` (keep drafts while the product of the draft head's top-1 probabilities >= TAU) | **ALREADY-HAVE in substance** - the product rule exists for DMTP (`--draft-conf P`, generate.cpp:25541-25544 and :27729-27732: `chain *= dprob[T-1] >= o.draft_conf`), the MTP path carries the same per-draft probabilities (`dprob` out of `mtp.draft`, :25883/:25906) through the learned cost rule (`SAGUARO_SPEC_COST` -> `mtp.set_chain_rule`, mtp.cpp's chain_rule_(idx, pj)) and the per-draft `--spec-min-p`; the report's gap list does not name it. A fixed-tau cut on the plain MTP path would be a small follow-up on the existing `dprob` if the manager wants the letter (open question 1) | - |
| q4_spec.cu's `top1_prob` / widened `pack_report` / `tail_prep` kernels, q4_serve.hpp's SPEC/SPEC2 lines, q4_engine.cu's argmax-row widening | **NOT PORTED** - q4lite engine machinery for the pieces above; the driver's SPEC columns are optional (saguaro-qfn prints no SPEC line - its draft counts ride the DONE line's tail fields, generate.cpp:26218-26220 - and the README says so) | - |
| `q4_draft_sim.cpp` + `dump_sim.py` (the GPU-less replay over recorded outputs) | **NOT PORTED** - the simulator models q4lite's own LookupCfg semantics (its `min_match = 0` lookup-off rule, its warm-window loop) and q4lite's measured verify-cost table; neither exists here. This tree's drafter-level replay is `suffix_drafter_test --simulate` (which now runs the ported SuffixDrafter); the README names it | - |
| `terminal/data/settings-register.json` | **NOT APPLICABLE** - their app's settings registry; this tree has no terminal/ | - |
| The maya tree's own `src/spec/suffix_drafter.cpp` (the elastic-table variant, namespace maya) | **UNTOUCHED** - upstream's commit touches the shared engine copy only, the report's backend is "QFN spec", and the maya copy has diverged (its own table growth, `find_slot`'s fresh flag); a port there would be a redesign, recorded as open question 6 | - |

## 2. What changed (four named-path commits over base ec20e9978)

- **4f1b3e801** step 1 - the port itself:
  - `engines/qfn/include/strata/spec/suffix_drafter.hpp` (+25/-1) and `engines/qfn/src/spec/suffix_drafter.cpp`
    (+223/-1): `set_consensus(N)` (with two or more earlier occurrences of the current suffix only the continuation
    they AGREE on is proposed - the keys, braces and separators of a repeated record, not its values; a single
    occurrence is taken only when its context match is N+ tokens), `set_numeric(d0)` / the free
    `numeric_progression_draft` (counting, ids, table columns that are polynomials of the row - the backward
    difference table at the last known sample advanced one sample at a time, degree 0..3; wins over the lookup
    when it proposes at least as many tokens), `last_source()` (0 none / 1 lookup / 2 numeric; a numeric proposal
    reports max_match), `configure_from_env()`, and `propose` split into `propose_plain` (the old body verbatim)
    + the new propose that weighs the two.
  - `engines/qfn/src/program/generate.cpp` (+2): `sfx.configure_from_env();` after each SuffixDrafter
    construction, upstream's comments with the renamed envs.
  - `engines/qfn/src/spec/suffix_drafter_test.cpp` (+153): upstream q4_draft_test.cpp's six numeric cases ported
    to the SuffixDrafter API (counting ending after 39; ending mid-40; the wrong partial number; the csv
    n/n^2/n^3/noise rows stopping at the unknown column; the csv pending after the first digit of 1000; no
    digits) plus the consensus cases (the agreed continuation only, source 1, the shared match length; a single
    occurrence below the threshold proposing nothing where the plain lookup would) and `configure_from_env`
    (DIGIT0 arms the numeric drafter; CONS alone proposes nothing on a counting history; unset = the plain
    drafter), with the env restored afterwards. The pre-existing randomized soundness test is untouched and
    passes (the defaults make the new propose() the old body).
  - `tools/test_repeatable_switches.py` (+2): the two new env reads classified **NEUTRAL** - they change which
    tokens are DRAFTED; the verify window decides every emitted token (the tree's own draft-source contract,
    strata/spec/draft_source.hpp:3-4: "a source can only change the speed, never the output"), so the answers
    are the plain run's; `--repeatable` touches neither (apply_repeatable, generate.cpp:999-1035, names no
    drafter option) - the same classification SAGUARO_MTP_CATCHUP_ALL and SAGUARO_SPEC_COST carry.
- **3d765fb03** step 2 - `bench/c1json/`: `c1json_run.py`, `mk_prompts.py`, `summarize.py`, `prompts/` (15
  files) byte-identical to upstream; `README.md` adapted (the origin, the saguaro-qfn example with the two arms,
  the SPEC-column note, the simulator substitution). The driver speaks the engine's own line protocol -
  `GEN <max_new> [keys] <ids>` in, `INFO`/`READY`/`ERR`/`T`/`STAT`/`DONE` out - which saguaro-qfn already
  speaks: `done[1..5]` are produced/prompt/prompt_ms/decode_ms/finish as the driver reads them, and
  `temperature=0` is one of the GEN keys the engine parses (generate.cpp:21953-21955).
- **ef3b5b013** step 3 - `docs/SETTINGS.md` (the two rows in the Qwen section) + `tools/test_settings_doc.py`
  (the two names in ENGINE_CHECKED's Qwen section).
- **56d55fa5c** step 4 - `scratch/port-strata-c1-drafting/run.sh` (force-added past the gitignored scratch/,
  the house way; mode 644): the manager's card script, four modes (host / build / ab / dry), section 5.

**Switch posture (the plan's rule):** default OFF - the two env variables unset make `cons_single_ = 0` /
`digit0_ = -1`, so the new `propose()` calls `propose_plain` alone (the old body verbatim) and the OFF path is
bit-identical by construction, pinned by the repo's exact test (suffix_drafter_test, unchanged expectations for
the default path plus the randomized soundness test). With the variables set, the DRAFTS change but every emitted
token is still decided by the verify window, so the answers are the plain run's - the card A/B (section 5) is the
per-class proof the plan asks for; nothing turns on by itself. Upstream ships the same way ("Everything is off by
default; the default decoder ... unchanged").

**License:** Strata is MIT; NOTICE.md:3,7 already credits Strata tree-wide ("their MIT License and copyright
notices are kept unchanged in LICENSE and engines/qfn/LICENSE and apply to this code") and engines/qfn/LICENSE
is that license unchanged - the gu-nt512 precedent for a Strata-sourced port (no NOTICE edit; the commits and
the file headers name the source; the C1 README names de8d8c508 at the top). VERSION/CHANGELOG untouched (the
release process owns them; target 1.3.6, the tree at 1.3.5-dev).

## 3. The MTP tail refresh audit (the report's second named gap - why nothing was ported)

Upstream's `--mtp-tail T` exists because q4lite's base refresh feeds the drafter the WHOLE verified window
(q4_mtp.cu's `spec_enqueue_wait`: `build_refresh_ids(..., N, ...)` + `body(N, ...)` - one N-row drafter pass
after every window, and its host windows run 2..16 tokens wide), so limiting the refresh to the last T kept rows
saves a wide pass at the cost of "gaps where earlier kept rows were not fed" (draft quality only).

This tree's default is already past that: `stage_round` (engines/qfn/src/core/mtp.cpp:1823-1825) runs the round
"for the cells up to the accepted row a (T = a + 1): the K/V of the rejected rows is not caught up - no later
read reaches a cell past the one being drafted and the next round writes it first" (#783 PR-i, the tree's own
merge of the upstream optimization), with `SAGUARO_MTP_CATCHUP_ALL=1` (mtp.cpp:82-89) as the whole-window opt-in
- i.e. q4lite's base behavior is our opt-in, and its `--mtp-tail` benefit (do not refresh rejected rows) is our
default. What would remain is q4lite's further restriction - the last T of the KEPT rows - and it does not map
well here:

1. **The windows are small.** `kVerifyMaxT = 8` (verify_kernels.hpp:21); `--lookup-chain` is clamped to 0..7
   (generate.cpp:3449) and the total window to 8 (:4026-4029). The catch-up is `a + 1 <= 8` cells; q4lite's is
   up to 16 rows. The saving a tail buys grows with window width, and this tree's does not get that wide.
2. **The gaps would be read.** This tree's drafter attention is "DENSE over every cell the layer has seen"
   (mtp.hpp:16-18) and the round's chain starts at row a - skipping kept rows 0..s-1 leaves cells the chain's
   attention reads holding the previous round's speculative K/V. q4lite accepts that for draft quality; here it
   would be a new quality trade the report does not ask for, on the one path (the draft chain's inputs) the
   ported code was supposed to leave alone.
3. **The re-staging is unverifiable off a card.** Feeding rows s..a instead of 0..a means staging the round's
   tokens/positions/source-R at an offset and re-pointing `h_row_[0]` (stage_round:1852, capture_round's
   copy_row_to_first at :1472), across the serial path (draft), the pipelined one (chain_launch, :2146), the
   coupled graphs and the Metal entry (mtp.cpp:1908-1921's SAGUARO_GPU_METAL branch -> metal's mtp_draft) -
   graph-capture machinery with no CPU-runnable test.

Verdict: the tail refresh's benefit is ALREADY-HAVE in substance here (#783's default), its remaining edge is
marginal at this tree's window widths, and its cost (a KV-gap quality trade plus an unverifiable re-staging of
four graph paths) is not warranted by the report, which lists it among the commit's features while naming the
consensus/numeric sources as THE gap for this tree. Recorded, not ported; it would only need revisiting if host
windows ever grew past kVerifyMaxT = 8 rows.

## 4. Fidelity verification

- `engines/qfn/include/strata/spec/suffix_drafter.hpp` / `engines/qfn/src/spec/suffix_drafter.cpp`: the ported
  files diff clean against upstream's post-change versions with `STRATA_SUFFIX_` -> `SAGUARO_SUFFIX_` applied
  (`diff <(git show de8d8c508:... | sed 's/STRATA_SUFFIX_/SAGUARO_SUFFIX_/g') <the ported file>` empty for
  both) - and the pre-change bases were byte-identical to this tree's files before the port, so the whole change
  is upstream's with the rename layer.
- `bench/c1json/c1json_run.py` / `mk_prompts.py` / `summarize.py` / `prompts/*`: diff-verified byte-identical
  to `de8d8c508:tools/bench/c1json/...`.
- The generate.cpp lines carry upstream's comments with the renamed envs (the two site comments are upstream's
  two variants verbatim past the rename).

## 5. Tests run and their results (all CPU-only, nice -n 19, one at a time; no GPU, no engine, no nvidia-smi)

- `suffix_drafter_test` (the repo's exact test for the ported code), three ways:
  - direct: `g++ -std=c++20 -O1 -Wall -Wextra` (zero warnings) -> "suffix_drafter unit tests: OK", rc 0;
  - the repo's CMake in a NEW dir (`scratch/port-strata-c1-drafting/build/cmake`): fresh configure of
    engines/qfn (no GPU backend, `-DSAGUARO_BUILD_TESTS=ON`), `--target suffix_drafter_test` (clean), the ctest
    listing pre-check first (98 tests registered - ctest exits 0 when it finds none), then
    `-R '^suffix_drafter_test$'` -> **1/1 Passed (Test #33)**;
  - again through the card script's `host` mode -> **HOST GATE PASSED** (the same 1/1).
- `tools.test_repeatable_switches` -> **5 OK** (the two reads classified NEUTRAL; neither list stale; no overlap).
- `tools/test_settings_doc.py` -> **5 OK** (both checked names on the page; the list stable).
- `tools/saguaro/rename_upstream.py --check` -> **CHECK OK** (the `tools/test_check_pre75.py` MAYA_LING_SWIGLU /
  MAYA_USE_HIP hits are the pre-existing reported-kept ones, as the sibling ports recorded).
- `tools/check_hip_compat.py` -> rc 0 ("every CUDA name and header the HIP build compiles has a mapping, no
  inline PTX, and no void* arithmetic"; the SyntaxWarning line is the harness's, pre-existing);
  `tools/check_pre75.py` -> rc 0 (181 CUDA sources; the port adds no intrinsic - plain C++17).
- `bench/c1json`: `py_compile` clean on the three .py files; all 15 prompt JSONs parse; `--help` rc 0 on the
  driver and the generator; the driver exercised end to end against a fake engine speaking the line protocol
  (`scratch/port-strata-c1-drafting/test_driver.py` + `fake_engine.py`, untracked, the Renderer stubbed - no
  tokenizers/jinja2 on this box): the plain arm's runs parse (made/finish/ids/decode_tps/prefill_tps/sha), the
  `--ref` arm comes out `identical=True` on both prompts with `--env SAGUARO_SUFFIX_CONS=12` recorded in the
  result, and `summarize.py` prints the side-by-side table with the id column.
- The card script's verdict parser (the EXACTNESS/SPEED lines) on fabricated result files: PASS -> rc 0 with the
  per-kind SPEED lines and the grading legend; an answer moved -> rc 2 naming the prompt, its common prefix and
  `tools/qfn/kl.py`; an errored run -> rc 2.
- The card script off-card: `bash -n` clean; the dry runs print every mode's commands (the synthetic config's
  filter drops exactly `--serve --batch --slots --batch-mtp --batch-groups --tokens --session-dir
  --session-dir-days --window-hashes` and keeps `--pack --ple-gguf --max-context --mtp --spec --gpu`; TOK
  resolves to the config folder's tokenizer.json; TEMPLATE falls back to `tools/qwen4/chat_template.jinja`; the
  ON arm carries the two `--env` switches); the error paths (unknown MODE, ab without CFG, a missing CFG, the
  missing tokenizers/jinja2 packages, a bad BUILD_KIND) fail with their messages. The `build` and `ab` halves
  are NEVER run off a card host - the manager runs them per class.

**The manager's GPU list (never run here - no nvcc/hipcc on this box, no engine, no nvidia-smi, not even a
query), per host class (the plan's 12-07 rule; the script's header names them too):**

1. **build** (the first real compile of the generate.cpp lines and the ported host code per backend):
   T4 sm_75 `MODE=build BUILD_KIND=cuda BUILD_ARCH=75`; RX 9070 XT gfx1201 `BUILD_KIND=hip BUILD_ARCH=gfx1201`;
   P40 sm_61 `BUILD_KIND=cuda BUILD_ARCH=61` (a CUDA 12.x toolkit; CUDA 13 refuses sm_61); Mac Metal
   `BUILD_KIND=metal` (the Metal project compiles the shared spec sources + generate.cpp,
   engines/qfn/metal/CMakeLists.txt:105/:131). All four classes APPLY to the build - the change is host-side C++
   every backend compiles.
2. **ab** (the exactness + speed grade, ONE build serving both arms - the switch is an env): per class,
   `MODE=ab BIN=<the class's saguaro-qfn> CFG=<the card's Qwen4 config>`; the script prints EXACTNESS (the
   greedy ids of every C1 prompt identical between the arms; exit 2 falsifies the bit-identity claim and names
   the first differing prompt) and SPEED on vs off (the median decode tok/s per arm, overall and per kind), then
   grade POS/NEU/NEG into plans/q1/PORT-RESULTS.md: POS = the C1 kinds (count/csv/toolcall/extract/table/array)
   move and free does not; NEU = nothing moves; NEG = an answer moved or the C1 kinds regress. T4 sm_75 and
   gfx1201 APPLY as served classes; P40 sm_61 and Mac Metal ab where those classes serve Qwen4 (optional - the
   build row is what they owe).
3. If any arm's answer moves (the QFN verify contract says it cannot - draft_source.hpp:3-4; the
   window-width-bit caveat in docs/SETTINGS.md's `--suffix-draft` row is the ds4 engine's): `tools/qfn/kl.py`
   for the spread, and the NEG grade.
4. Optional, the fuller measurement: the c1json bench per `bench/c1json/README.md`'s example (all 7 kinds x
   both sizes, REPEATS for the tok/s medians) - it needs the pack's tokenizer.json + chat template and a python
   with tokenizers + jinja2 (this box has neither package; the script dies with that message, by design).
5. `suffix_drafter_test` on the card machine is optional (a CPU test; green here three times - direct, through
   the repo's CMake, and through the card script's host mode).

## 6. Open questions

1. `--mtp-conf`'s letter - a fixed tau product cut on the PLAIN MTP path - is not ported (section 1): this
   tree has the product rule for DMTP (`--draft-conf`), the learned cost rule on MTP (`SAGUARO_SPEC_COST`'s
   chain rule over the same `dprob`) and the per-draft `--spec-min-p`; the report's gap list excludes it. If the
   manager wants the letter, it is a small follow-up on the existing `dprob` (the DMTP branch's shape at
   generate.cpp:25541-25544 applied to the MTP arm).
2. The tail refresh (section 3) would only need revisiting if host windows ever grew past kVerifyMaxT = 8 rows.
3. `SAGUARO_SUFFIX_DIGIT0=15` (the script's and the README's default arm value) is upstream's Qwen4 value -
   the '0' token id in the tokenizer the C1 prompts were sized with (`tokenizer-compat/tokenizer.json`); check
   it against the pack's own tokenizer before grading (both files say so).
4. `SAGUARO_SUFFIX_CONS=12` is upstream's example (`--lookup-cons 12`); the env is free per run, so the card A/B
   can vary it - whether a different threshold measures better on the fleet's packs is the manager's call, not
   a code default (the shipped default is off).
5. A numeric proposal reports `last_match() = max_match` (64 at this tree's construction) - upstream's
   semantics, ported exactly - so the DraftPolicy sees numeric drafts as maximally confident. If the T4 A/B
   shows the policy over-extending windows on numeric drafts, that reporting is the knob (it is upstream's
   line, not this tree's).
6. The maya tree's diverged `src/spec/suffix_drafter.cpp` (the elastic-table variant, namespace maya) is
   untouched; if the maya engine ever wants the C1 sources, it is a separate port onto its own table design
   (its `find_slot` carries a fresh flag the strata copy does not).
7. The survey's window caveat (its own review's N1: the 172-commit cut is narrower than the plan's input
   definition) does not bear on this item - de8d8c508 is inside the 172 and its content was read from the
   object store directly.

## 7. Boundary disclosures

- No GPU run, no engine run, no nvidia-smi (not even a query); no nvcc/hipcc exists on this box - the engine
  target was never built here, and generate.cpp's two added lines are compile-gated by the manager's builds
  (they call the method the test build proves exists and callable).
- The cited `/data/llm/saguaro-q1-up-strata-1207/` report and `/data/llm/ref` were NOT opened (off-limits); the
  source report was recovered from this repo's git history (14085eb51) and the upstream commit's diff from the
  local object store, both into `scratch/port-strata-c1-drafting/`. No network operation.
- One misfired redirect wrote a copy of an in-repo file (upstream's pre-port suffix_drafter.hpp with the renames
  applied - content this repo's object store already holds) to `/tmp/x` before the rule was re-checked; the
  sandbox refused the removal, so the stray file may sit there. No external data was read or written; from that
  moment on, relative paths only. One `cd` into `scratch/` for a ctest run happened inside the worktree
  (subsequent runs used `ctest --test-dir`); the Read/Edit/Write tools took absolute paths inside the worktree
  (their schemas require them) - every bash command used relative paths.
- `serve/qfn_engine.py` untouched; the generated-file rule is moot (engines/qfn/serve and
  tools/saguaro/extract_qfn_engine.py do not exist in this tree - 3b064de7d made qfn_engine.py the source; the
  precedent 591e41cda/682d53ddb recorded). `serve/` reads no new setting (the two switches are engine-side env
  reads, so test_settings_doc's serve-side scan is unaffected).
- VERSION/CHANGELOG/NOTICE untouched (section 2). The PLAN is left uncommitted (its own exclude); the plan's
  "never commit REPORT/PLAN files" line yields to the run brief's "write and commit it" for this report, the
  house precedence (591e41cda and the siblings recorded); REPORT-*.md is named by the shared info/exclude (confirmed via git check-ignore), so
  this file is force-added past it, the house way.
- `scratch/` is gitignored; only `run.sh` was force-added (the house way for card scripts). The exercise
  artifacts (test_driver.py, fake_engine.py, verdict_body.py, the fabricated result files, synth_config.json,
  synth_tok/, ref_run_maya630.sh, the recovered report + the upstream diff, build/) stay untracked.
- Named-path commits (git add of the named files only, never -A); no Co-Authored-By / Claude-Session /
  Assisted-by lines (the range's trailers verified empty); no sub-agents; no git stash; no pkill -f / pgrep -f.