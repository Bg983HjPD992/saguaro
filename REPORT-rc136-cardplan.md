# REPORT-rc136-cardplan - the 1.3.6 card plan, the run sheet and its runner

Task: `PLAN-rc136-cardplan.md` (Ken 12-09). Role: coder. Base: `saguaro/q1-int-136` tip `012ce0bc8` (the plan's
base - it exists; the worktree's branch `saguaro/q1-rc136-cardplan` was found at `ec20e9978` and was
fast-forwarded to `012ce0bc8` before any work). **No GPU anything was run**: no CUDA/HIP test binary, no engine,
no server, no build, no nvidia-smi load - the cards serve other work, so every check here is CPU-only and every
card run is left to the manager (listed below). The PLAN stays uncommitted (the house way); this report is
force-added past the shared `info/exclude` that names it (line 939) - the house way. No attribution lines.

## What the plan asked for, and what was delivered

The plan: output `docs/design/CARDPLAN-1.3.6.md` plus scripts under `tools/card_tests/` where missing - per
host class (4x T4 mangonel, RX 9070 XT mortar, P40 Paul GPU 1 only, M2 Max Mac) the minimum loads that cover
every branch (toggles grouped per load, KL only for inexact, greedy identity for exact, 2 loads for speed
claims), the order, the expected minutes, and what each PASS needs; reuse `tools/card_tests/port_batch.py` and
the rc135 drivers (which are not in git - describe, do not copy).

Delivered, in three commits on the base:

1. `12b54b259` - `docs/design/CARDPLAN-1.3.6.md` (new, 368 lines): the run sheet. Four host-class load tables
   (mangonel 15 loads MG-1..MG-15, mortar 7 MT-1..MT-7, Paul's P40 5 PP-1..PP-5, M2 Max Mac 2 MC-1..MC-2),
   each row carrying its branches (with merged/pending state), the grouped switches off->on, the exactness gate
   (identity vs KL vs n/a), the probes, an estimated minutes at reps=1, and the PASS needs; the cross-cutting
   rules every load inherits (with their sources named); the order and the window budget; the P100 host and the
   no-card entries (gfx90a, the Windows RAM tier, the flagged q36 block) as side sections; "Left for the
   manager"; "Open questions".
2. `891993c92` - `tools/card_tests/switch_ab.py` (new, 506 lines) + the plan's worked example of it: the runner
   for the hand loads that toggle an env switch (the rc135 `run_switch_ab` pattern, in git this time).
3. `0a23acb3a` - a correction to the plan's source note (the merged/pending counts; see "Corrections" below).

## The source substitution (disclosed - the plan's input file is unreadable from the worktree)

The plan names `/data/llm/logs/opencode-dev/plans/q1/CARD-BATCHES.md` ("every entry marked 1.3.6 with its card
note", copied in as `./CARD-BATCHES.md`). That path is outside this worktree and the run's rule is to stay
inside it; the file also has no copy in git (the pickaxe and `log --all` are empty for it, and three earlier
reports record the same finding: `saguaro/q1-rc135-cardplan:REPORT-rc135-cardplan.md`, `INT-136-LIST.md`'s own
header, `saguaro/q1-c136-changelog-draft:REPORT-c136-changelog-draft.md`). So **no `CARD-BATCHES.md` was copied
in**, and the 1.3.6 entry set was reconstructed from the in-repo sources instead, the substitution disclosed at
the top of the plan document:

1. `INT-136-LIST.md` (repo root, on this base) - the 109 review-passed 1.3.6 branches, in merge order, with
   each one's tip, verdict and what it does. 59 of the 109 are merged into the base `012ce0bc8`; 50 are pending.
2. `docs/CHANGELOG.md`'s "Saguaro 1.3.6 (unreleased)" section (what the merged branches landed) and the draft
   at `saguaro/q1-c136-changelog-draft:docs/CHANGELOG-1.3.6-DRAFT.md` (every review-passed 1.3.6 branch's
   user-facing line, including pending ones). Many lines carry the branch's own card note ("the card runs are
   owed", "T4, P40 and the AMD builds are the manager's", "the RX 9070 XT A/B of every one is owed") - those
   notes are what route a load to a host class.
3. `tools/card_tests/port_batch.py`'s own per-class curation (`HOST_CLASSES_CURATED` / `NUMERICS_CHANGING` /
   the ports' `run.sh` host sections) - on the unmerged branch `saguaro/q1-port-card-batch` (#103).
4. The 1.3.5 card checks whose code ships in 1.3.6: `saguaro/int-135:REPORT-int-135.md`'s 18-item list.
   `saguaro/int-135` is NOT an ancestor of `release/1.3.5` (verified), so its engine branches (bl46, bl47,
   bl49, bl5, k4c, ds4-ep, minp, p100-sm60, bl37b) are 1.3.6 content and their card checks are still owed.

If the manager's `CARD-BATCHES.md` groups the entries differently, the plan's load IDs are the place to
re-cut: each load names its branches, so a batch regroup is a re-ordering of rows, not new work.

## The reuse the plan asked for

**`port_batch.py` - delegated, not copied.** The port branches (every `saguaro/q1-port-*`) are the plan's
"reuse `port_batch.py`" case. The tool is NOT in this tree - it lands with `saguaro/q1-port-card-batch` (#103,
MERGE-WITH-NITS, tip `166a1c6d3`) - so the plan describes what it does and why the port branches are delegated
to it (one `port_batch.py --host <class>` run per class after #103 lands) instead of giving them hand loads or
copying the tool. The plan spells out port_batch's per-class map and discloses three exceptions the manager
should know before the run: (a) **hy4-lend is missing from `NUMERICS_CHANGING`** although its REPORT and the
1.3.6 changelog line both say the answers CAN differ with it on (an expert moving between VRAM and the CPU lane
changes the last bits) and its `run.sh` grades by md5 with `KL=1` running `bench/hy4/kld_seed.py` - so the
batch would grade it by greedy identity and a legitimate last-bit move would read DIFFERS; add `"hy4-lend"` to
`NUMERICS_CHANGING` when #103 merges, or run it by hand with its own `run.sh`. (b) **glm-hc3-deadlock is
curated `{"t4"}`** although the fix is the cooperative launch's HIP mapping (upstream PR #1545) for a decode
deadlock on HIP - the card that exercises it is mortar's, so grade it on amd and treat the t4 grading as a
compile smoke. (c) the two real merge blocks (strata-mtp-vram's SETTINGS.md vs the unreviewed
strata-c1-drafting; glm-hc3-deadlock's hip_compat vs ds4-decode-graphs's) are between port branches and resolve
at merge time under the "keep BOTH sides' intent" rule.

**The rc135 drivers - described, not copied.** `scratch/rc135-cardplan/` (on the `saguaro/q1-rc135-cardplan`
worktree) holds the 1.3.5 card drivers: `common.py` + nine drivers (one per engine/host) + `RUN.md`. They are
not in git by design (that plan said the drivers are not in git; they stay under that worktree's gitignored
`scratch/`), so the plan **describes** them - the nine drivers and their modes, `RUN.md`'s order and budget,
and the two review rounds' fixes (H1 the on-arm log-line gate, H2 the k4c `skip_window` deadlock, M1 the failed
window entry releasing its CLAIM, M2 `main()` sweeping leftover servers, M3 Paul's per-arm GPU-1 VRAM recheck,
M-A mortar's rocm-smi parse by metric name, M-B a mode's combined verdict) - and copies nothing. What carries
into the 1.3.6 loads is that behaviour, which `switch_ab.py` and the plan's rules section restate.

**`switch_ab.py` - the new script the plan's loads needed.** The plan says "scripts under `tools/card_tests/`
where missing". The missing runner was for the hand loads that toggle an env switch and are NOT port branches
(the port branches go to `port_batch.py`; the no-switch loads go to the existing tools - `save_restore.py`,
`pause.py`, `elastic_start.py`, `k4c_glm_start_batch.sh`, `mortar_pressure.sh`, `p40_sweep.sh`, `minp_sweep.sh`,
`p100_kl.py`, `ds4_w4a8_kl.py`, `amd_ds4mm3_rerun.sh` - or a serve + log read, or a manual build-vs-build A/B
for the 8-gram suffix load MG-2, whose branch adds no runtime gate: verified, `src/spec/suffix_drafter.cpp`
carries no `getenv`). `switch_ab.py` is that runner: one load's off/on arm pair interleaved (`--reps`, default
1 = the two loads a speed claim needs) on ONE engine through `cardrun`'s test copy, carrying the house lessons
(the explicit-off rule, the on-arm `--need-line` gate, the figures from the reply's `timings` first / the engine
log's DONE second / wall last, greedy identity or the printed KL command, the card state sampled per run, one
PASS/FAIL line + a row in port_batch's format + `runs.jsonl`/`results.json` under `--out`, `--dry-run` writing
nothing). Its pure helpers restate `port_batch.py`'s (which is not in this tree) so the tool is self-contained
and the two print rows that read alike.

## Tests run and their results (all CPU-only; the plan names no test modules, so none was run)

The run rule is "run ONLY the test modules the plan names" and the plan names none, so **no `test_*.py` module
was run**. `switch_ab.py`'s logic was verified three CPU-only ways instead:

- `python -m py_compile tools/card_tests/switch_ab.py` - rc=0.
- `--dry-run` over a fake Qwen4 config (under the gitignored `scratch/rc136-verify/`) - rc=0, printing the plan
  (config, exe, off/on arms, exactness, reps, band, need-lines, probes, gpu-state, the owed assets) and writing
  **no** folder (the rc135 pre-dry-mkdir lesson: confirmed `scratch/switch-ab-*` does not exist after the run).
- The error paths: `--off` missing (argparse exit 2), `--off` without `=` (refused by name, exit 1),
  `--exactness kl` with no `--kl-cmd` (the kl-owed NOTE, rc=0).
- A scratch assert-script (`scratch/rc136-verify/verify_switch_ab.py`, gitignored, not a unittest module) over
  the pure functions - all passed: the band edges (2.0 POS in, 1.9 NEU, -2.0 NEG in), DIFFERS (identity + sha
  differ) vs KL-OWED (kl + sha differ), the `probe_figures` source order (timings > done > wall) and read8k's
  read figure, `parse_done` taking the last DONE line, `update_results`' header-seed / replace-by-(load,host)-key
  / headerless-file behaviour, `load_figures`' sha fingerprint (match / differ / empty), `write_arm_config`'s
  env overlay (the override wins, the live config is only read), `out_guard`'s install-tree refusal and
  `--out-inside`, `port_guard`'s two refusals (the production port, the config's own port).

The env-overlay mechanism was read against the real server, not assumed: `serve/server.py`'s `child_env()`
copies `os.environ` then overlays the config's `env` block (server.py:3574-3582), so the config's env wins -
which is why `switch_ab.py` writes each arm's env into the TEST COPY's env block rather than only the process
env. The 8-gram suffix load's "no runtime switch" was verified the same way (the branch's diff adds no `getenv`).

No engine, no card, no build, no server: the compile/serve/measure runs are the manager's (below).

## Left for the manager (every GPU run - nothing here was run)

- **Every load in the plan**, on its box, in the plan's order (mangonel -> mortar -> Paul's P40 -> the P100
  host, the Mac whenever its window opens; fixes and start-completeness first, speed-claim pairs last, the
  `port_batch.py` run last per host). The plan's "Left for the manager" section lists them per class.
- **The four `port_batch.py` runs** (`--host t4|amd|p40|mac`), after #103 (`saguaro/q1-port-card-batch`)
  merges, with the hy4-lend `NUMERICS_CHANGING` fix (or hy4-lend by hand with its own `run.sh`) and the
  glm-hc3-deadlock grading moved to amd.
- **The guided control arms** the drivers print recipes for but do not run: the mm3-tp control arm and the
  100K/262144 exit times (rc135's guided items), the ds4-ep refused shapes at setup, the holder mode (the
  rc-vram box's `HOLDER_CMD=`) if the window wants the qfn-prompt-reserve repro (a 1.3.5 check, int-135 #1).
- **The P100 host's first-run batch** (`docs/P100-TESTING.md`'s ~30-minute protocol - the sm_60 build on CUDA
  12.x, `gemm_h16_parity`/`qsa_select_bench`, the three generate runs + `p100_kl.py`'s gate, real use).
- **The Mac CI half** (not a card load): `tools/check_non_linux.py` green on a Mac checkout + `macos.yml` green
  on push (int-135 check 14).
- **The tools suite as the rc gate** if any card batch changes a tool input (int-135 check 17's words); this
  plan adds one tool (`switch_ab.py`) and changes no tool input, so nothing is owed from it - but a committed
  `test_switch_ab.py` (the house pattern for a `tools/card_tests/` tool) is left to the manager: the pure
  functions are written to be testable and the scratch exercise above drives them, but no test module was
  committed or run here because the plan names none and the run rule permits only the plan's named modules.

## Open questions (recorded, not blocking)

1. `CARD-BATCHES.md` is unreadable from this run and has no git copy (the third report to record it). The plan's
   load IDs are the place to re-cut if the manager's copy windows the batches differently.
2. The plan's minutes are estimates from the probe shapes and the boxes' known load times, not measurements -
   the first window on each box should re-time them (the rc135 `RUN.md` did the same).
3. The hy4-lend `NUMERICS_CHANGING` gap is a `port_batch.py` edit the manager makes when #103 lands; this plan
   flags it, it does not make it (the tool is not in this tree).
4. Whether the GLM engine is actually served on mangonel (the maya-960 curation says yes, the rc135 drivers had
   no GLM/T4 driver) decides MG-14/MG-15; if no GLM T4 config exists, those two loads move to mortar alongside
   MT-2 (the RAM-tier box).
5. The q36 flagged block: if the manager does not revive the `qwen35moe` family, MG-4's q36 half and the side
   section's q36 loads go, and `SAGUARO_STREAM_STAGE`'s load (MG-4) stands on its own (the general Speed-section
   part).
6. The 2x P40 box (issue #4's tester): whether it is in the window decides whether `p40_sweep.sh` runs the
   split-config sweep (the bl5 layer-split-as-one-unit shape) beside PP-1; Paul's own box stays GPU 1 only.
7. gfx90a and the Windows GLM RAM tier have no card in the fleet to run on (the plan records both as owed but
   unrunnable here); the manager's call is a borrowed-card window or shipping on upstream's validation.

## Corrections made during the run

- The step-1 commit's source note said "62 of the 109 merged, 47 pending" - a rough `git log --grep='Merge
  saguaro'` merge-commit count over the base range, not the per-branch ancestry test. The precise test (each of
  the 109 branch tips checked with `git merge-base --is-ancestor saguaro/q1-<b> <base>`, 0 unresolved names)
  gives **59 merged / 50 pending** against the base `012ce0bc8`. Corrected in `0a23acb3a`. The load tables' own
  merged/PENDING marks were re-verified against `012ce0bc8` independently (every "merged #N" row's branch is an
  ancestor of the base, every "PENDING #N" row's is not), so the correction is confined to the summary count.
- The base is a snapshot: `saguaro/q1-int-136` advanced from `012ce0bc8` to `5f6690717` (70 of 109 merged)
  during this run as the manager merged in parallel. The plan pins the base at `012ce0bc8` and says so; of the
  11 branches that merged after the base was taken, the only load-table row among them is MC-1's
  `maya-941-metal` (the rest are port branches - whose status `port_batch.py` collects from the refs regardless
  - or the i4 tooling branches), so no other table status turns on the base being a snapshot. The plan's note
  tells the manager to re-check a PENDING mark against the live tip at run time.

## Commits

- `12b54b259` - `docs/design/CARDPLAN-1.3.6.md` (the run sheet; named-path add).
- `891993c92` - `tools/card_tests/switch_ab.py` + the plan's worked example of it (named-path add + the doc edit).
- `0a23acb3a` - the source-note count correction (named-path edit of the one file).
- (this report) - `REPORT-rc136-cardplan.md`, force-added past the shared `info/exclude` that names it (line
  939) - the house way; the PLAN stays uncommitted.

## Hygiene

No GPU of any kind (no CUDA/HIP binary, no engine, no server, no build, no nvidia-smi load); nothing committed
but the two named files and this report; `serve/qfn_engine.py` and every generated file untouched; no paths
outside the worktree read, listed or written (the plan's `CARD-BATCHES.md` input is outside it and was left
unread, the substitution disclosed); scratch (`scratch/rc136-verify/`) stayed under the gitignored `./scratch/`;
named-path commits throughout (`git add` of the changed files, never `-A`); no attribution trailers; the three
commits each touch only their named paths.