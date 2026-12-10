# CARDPLAN-1.3.6 - the 1.3.6 card plan: the loads, the order, the minutes, the PASS needs

Task: `PLAN-rc136-cardplan.md` (Ken 12-09). Role: coder. Base: `saguaro/q1-int-136` tip `012ce0bc8` (the plan's
base - it exists; the worktree's branch was found at `ec20e9978` and was fast-forwarded to it before any work).
**No GPU anything was run for this plan**: no CUDA/HIP test binary, no engine, no nvidia-smi load - every load
below is for the manager's card boxes, and this document is the run sheet they run from. Nothing here is a
command for a worktree box except the `--dry-run` lines.

The four host classes the plan names: **mangonel** (4x Tesla T4, sm_75, CUDA 13, AVX1, llama-swap), **mortar**
(RX 9070 XT 16 GB, gfx1201, HIP, 96 GB RAM, single-node AMD Linux), **Paul's P40** (Tesla P40, sm_61, CUDA 12 -
**GPU 1 ONLY**, his box's rules below), and the **M2 Max Mac** (Apple Silicon, Metal). A fifth box - the Tesla
P100 host - carries 1.3.6 work too but is not one of the plan's four classes; it gets its own section at the
end, run by `docs/P100-TESTING.md`'s own protocol.

## The source (disclosed - the plan's input file is unreadable from the worktree)

The plan names `/data/llm/logs/opencode-dev/plans/q1/CARD-BATCHES.md` ("every entry marked 1.3.6 with its card
note", copied in as `./CARD-BATCHES.md`). That path is outside this worktree and the run's rule is to stay
inside it, and the file has no copy in git either - the pickaxe and `log --all` are empty for it, and three
earlier reports record the same finding (`saguaro/q1-rc135-cardplan:REPORT-rc135-cardplan.md`,
`INT-136-LIST.md`'s own header, `saguaro/q1-c136-changelog-draft:REPORT-c136-changelog-draft.md`). So no
`CARD-BATCHES.md` was copied in. The 1.3.6 entry set was reconstructed from the in-repo sources instead:

1. `INT-136-LIST.md` (repo root, on this base): the 109 review-passed 1.3.6 branches, in merge order, with
   each one's tip, verdict and what it does. 59 of the 109 are merged into this base (`012ce0bc8`); 50 are
   pending (the list below says which loads wait for which merge). Two cautions on those counts: the base is
   the tip `saguaro/q1-int-136` carried when the plan was cut, and that branch advances as the manager merges
   (it was at `5f6690717`, 70 of 109 merged, by the end of this run), so a load's PENDING mark means "pending
   against this base" - re-check it against the live tip at run time; and of the branches that merged after the
   base was taken, the only load-table row among them is MC-1's `maya-941-metal`, the rest being port branches
   (whose status `port_batch.py` collects from the branch refs regardless) or i4 tooling.
2. `docs/CHANGELOG.md`'s "Saguaro 1.3.6 (unreleased)" section (what the merged branches landed) and the draft
   at `saguaro/q1-c136-changelog-draft:docs/CHANGELOG-1.3.6-DRAFT.md` (every review-passed 1.3.6 branch's
   user-facing line, including the ones whose branch is still pending). Many lines carry the branch's own card
   note - "the card runs are owed", "T4, P40 and the AMD builds are the manager's", "the RX 9070 XT A/B of
   every one is owed" - and those notes are what routes a load to a host class below.
3. `tools/card_tests/port_batch.py` (on the unmerged branch `saguaro/q1-port-card-batch`, INT-136-LIST #103):
   its `HOST_CLASSES_CURATED` / `NUMERICS_CHANGING` / per-port `run.sh` host sections are the house's own
   per-class grading map for the port branches, and this plan reuses it rather than reinventing it (below).
4. The 1.3.5 card checks whose code ships in 1.3.6, carried forward: `saguaro/int-135:REPORT-int-135.md`'s
   18-item list. `saguaro/int-135` is NOT an ancestor of `release/1.3.5`, so its engine branches (bl46, bl47,
   bl49, bl5, k4c, ds4-ep, minp, p100-sm60, bl37b) are 1.3.6 content and their card checks are still owed.

If the manager's `CARD-BATCHES.md` groups the entries differently (a MANAGER mark, a batch the file windows
differently), the load IDs below are the place to re-cut: each load names its branches, so a batch regroup is a
re-ordering of these rows, not new work.

## What a load is, and the rules every load carries

A **load** is one card-window run: one engine, one config (the box's own `saguaro-<model>.json`, read-only),
one arm's env, the fixed probe set, greedy. A **speed claim** is two loads - the off arm and the on arm, run
back to back in one window (the plan's "2 loads for speed claims"). The toggles of one branch's switch family
are grouped into one load (the plan's "toggles grouped per load"): the off arm names every switch's off value
and the on arm every on value, explicitly.

Every load inherits the house lessons already baked into the tools (the sources are named so a run can check
them):

- **The window**: `tools/card_tests/harness/win4.sh NAME -- CMD...` - the CLAIM check and the write are one
  step under `flock`, held for the whole window (the 12-06 two-windows incident cannot repeat); the cleanup
  trap kills only the 8091-8099 test servers this window started. The per-host production protocol is
  `tools/release_gate.py`'s blocks: mangonel `sudo -n systemctl stop llama-swap` / start + `/tmp/mangonel.hold`
  + the quiet wait on the production log; mortar the saguaro service stopped only if it was active and started
  only if it was; **Paul's box** - see below. The Mac runs its own gate locally, never wrapped.
- **Paul's box rules** (the rc135 window's, verbatim): GPU 1 ONLY, `CUDA_DEVICE_ORDER=PCI_BUS_ID`, the idle
  check on his server log, the production Qwen4 stopped **by pid**, never his llama-swap unload API, never
  `systemctl`, the GPU-1 VRAM re-check right before EVERY model step (a llama-swap reload between two arms of
  one window is caught that way), no forced reload. The `/tmp/paul.hold` on mangonel keeps mangonel's agents
  off while the window drives his box.
- **The test copy**: `tools/card_tests/cardrun.py`'s `write_test_config` / `CardServer` - own port (the
  config's own port and the production port 5812 are refused), own engine log, own session/slot folder, own
  expert profile and learned-state files under the run's `--out`, no api_key, `SAGUARO_TEST_EXE` names the
  test build; a state path left under the install refuses the start. The run config itself is only read.
- **The explicit-off rule** (p40_sweep's, the rc135 switch A/Bs'): the off arm sets the switch's off value
  EXPLICITLY (`SAGUARO_X=0`), never leaves it unset - "off" then means what the row says it means, not
  whatever the engine's default happens to be that day.
- **The on-arm log line** (the rc135 review's H1): when a load names a `--need-line`, the ON arm's engine log
  must carry the switch's own start line; a switch that never took effect FAILS the load, it does not pose as
  a measured result. The line is checked on the ON arm only (checking the off arm's key cannot fail).
- **Exactness** (the plan's split): a change whose own report says the answers must not move is graded by
  **greedy identity** - the probes' answer shas must match across the arms (p40_sweep's identity gate); a
  change whose report says the numerics move (a different rounding, a new kernel body, a quant) is graded by
  **KL only** - the identity shas differing is expected and is not a red until the KL says so. The KL set for
  1.3.6 is listed under the port-branch section and in the per-load tables; the KL tools are the branches' own
  (`tools/qfn/kl.py`'s pass rule - mean KL ~0.01 for summation-order switches, a rounding change may only flip
  near-ties - `tools/ik2/kl.py`, `bench/hy4/kld_seed.py` via hy4-lend's run.sh, `tools/card_tests/p100_kl.py`).
- **The card state** (p40_sweep night 1's lesson): a delta measured across two clock states is not a result.
  Every run samples the card's state before it starts and after its probes (`tools/card_tests/p40_gpu_state.py`
  on the NVIDIA boxes; the rocm-smi shape on mortar - `mortar_pressure.sh`'s long CSV, name in field 2, value
  in field 3, or `--json`); the table compares same-state pairs only and prints the dropped ones with both
  states quoted. `--lock-clocks` / `--warm` are the operator's call, never the default (a production box).
- **One PASS/FAIL line** per load (`cardrun.verdict`'s shape), the figures in a row (the port-branch section's
  row format, so a load's row and a port's row read alike), and every run's figures in `runs.jsonl` under the
  run's `--out` (default under `scratch/`, never inside a tree that has a `saguaro-*.json` next to `saguaro.py`
  - the 189 GB lesson).

## The reuse: `port_batch.py` (delegated) and the rc135 drivers (described, not copied)

**`tools/card_tests/port_batch.py`** - the one card runner per host class for the **port branches** (every
`saguaro/q1-port-*`). It lives on the unmerged branch `saguaro/q1-port-card-batch` (INT-136-LIST #103,
MERGE-WITH-NITS, tip `166a1c6d3`); it is NOT in this tree, and this plan does not copy it - it lands with its
own merge and the manager runs it from there. What it does, and why the port branches are delegated to it
instead of getting hand loads here: it collects every port branch from git alone (tip, verdict, the switches
the branch's CODE adds - the report texts are never scanned, so a report quoting an env is not a switch),
grades each port per host class (the tracked `run.sh`'s host-classes section first, else its curated table,
else the default t4/amd/p40 + mac for a Metal port), merges them onto the base with `git merge-tree` plumbing
(a conflict confined to the report texts is MERGED-META and the chain carries on; a code conflict BLOCKS that
port and names the file), exports and builds the merged tree with the tree's own `tools/build.py`, then
measures each switch port's on/off arms INTERLEAVED (`--reps`, default 2) on the one merged engine through
cardrun's test copy - decode tok/s solo, 2 chats, an 8K read, greedy - with greedy identity as the default
gate and KL for the `NUMERICS_CHANGING` ports; ports without a switch share ONE before/after A/B. Rows go to
stdout and `--results` updates the manager's `PORT-RESULTS.md` (a `| task | host |`-keyed row is replaced).

So the port branches' card work is **one `port_batch.py` run per host class**, after #103 lands:

    ./tools/card_tests/port_batch.py --host t4  --config <box's qfn cfg> --base-build <dir|bin> --read8k <f> [--results ...]
    ./tools/card_tests/port_batch.py --host amd --config <box's cfg>     --base-build <dir|bin> --read8k <f>
    ./tools/card_tests/port_batch.py --host p40 --config <box's cfg>     --base-build <dir|bin> --read8k <f>
    ./tools/card_tests/port_batch.py --host mac --config <box's glm cfg> --base-build <dir|bin> --read8k <f>

(`--dry-run` prints the collect/merge/build/measure plan and runs nothing; the 8K-read prompt file is owed for
a real run; a production install is only read through, never built into.) The per-class map that run grades
on, from its own curation and the ports' `run.sh` sections - **T4**: draft-costing, ds4-decode-graphs (the
T4 home), glm-hc3-deadlock (see the exception below), gu-nt512, hy4-lend, idx-fp16-rope-lazy (smoke),
maya-1166, maya-960, mmap-page-bound, poly-draft-head, poly-qwen4-fusion, strata-c1-drafting; **AMD**:
gu-nt512, hip-int8-prefill, hip-kv-graphs, hy4-lend, idx-fp16-rope-lazy (the real KL - the fp16 path is HIP),
poly-hip-gdn-scan (amd-only per its run.sh); **P40**: basalt-draft-costing, basalt-memhold, basalt-robustness,
ds4-decode-graphs (needs CUDA 12.x - Paul's box is CUDA 12), gu-nt512, idx-fp16-rope-lazy (smoke),
mmap-page-bound, ple-reader-lock, poly-draft-head, poly-looped-sidecar, poly-qwen4-fusion, strata-c1-drafting;
**Mac**: maya-941-metal (both halves - build maya-metal + the GLM pack A/B + slots; the class the item exists
for). The 13 no-code ports (the audit / already-have branches) get a NO-CODE row, nothing measured.

Three exceptions the manager should know before the run (all disclosed, none blocking):

- **hy4-lend's gate**: its REPORT and the 1.3.6 changelog line both say the answers CAN differ with it on (an
  expert that moves between VRAM and the CPU lane changes the last bits, as with `SAGUARO_HY4_HOT`), and its
  `run.sh` grades by tokens' md5 with `KL=1` running `bench/hy4/kld_seed.py` + the engine's `--kld`/`--kld-save`
  when they differ - but `port_batch.py`'s `NUMERICS_CHANGING` set does NOT list it, so the batch would grade
  it by greedy identity and a legitimate last-bit move would read DIFFERS. Add `"hy4-lend"` to
  `NUMERICS_CHANGING` when #103 merges (or run hy4-lend by hand with its own `run.sh`, which carries the KL).
- **glm-hc3-deadlock's class**: the curation says `{"t4"}` ("GLM served on T4; its run.sh's t4 line says no
  keyword"), but the fix is the cooperative launch's **HIP** mapping (upstream PR #1545) for a decode deadlock
  on HIP - the card that exercises it is mortar's, not the T4's. Grade it on **amd** (the GLM HIP decode runs
  to completion, no deadlock) and treat the t4 grading as a compile smoke.
- **the two real merge blocks** (strata-mtp-vram's SETTINGS.md vs the unreviewed strata-c1-drafting, and
  glm-hc3-deadlock's hip_compat vs ds4-decode-graphs's) are between port branches on today's tree; they
  resolve at merge time under the "keep BOTH sides' intent" rule (INT-136-LIST's conflict forecast).

**The rc135 drivers** (`scratch/rc135-cardplan/`, on the `saguaro/q1-rc135-cardplan` worktree) are the 1.3.5
card drivers: `common.py` (the window - the win4.sh CLAIM under flock + release_gate's per-host production
blocks, the VRAM fail-fast, the A/B template `run_ab` - warm-up, solo, 2 chats, the 32K read, the greedy-token
match, the tok/s table reported never decided - the switch A/B `run_switch_ab`, the ctest guards, the holder
start/stop, the Pascal-tier compile check, the KL/acceptance helpers, and the driver main) plus **nine
drivers, one per engine/host**: `drv_qfn_t4` (ab, holder, kvelastic, q5_0, spec, ple, minp, repeatable),
`drv_qfn_p40` (ab, compile sm_61), `drv_qfn_p100` (build, kernels, kl, serve, arms), `drv_ik2_t4` (ab, bl37b's
loud refusal - the switch is Pascal-only - lane), `drv_ik2_p40` (ab, bl37b's real A/B + the 512-token KL,
compile), `drv_ik2_amd` (ab, hipcompile - the merged `.inc` chain's first full HIP compile, rdna checks 7+8
with the L-b rule), `drv_mm3_t4` (ab, tp - save_restore + park_beside under `--tp`), `drv_glm_mortar` (ab, k4c
- delegates to `k4c_glm_start_batch.sh`, skip_window), `drv_ds4_t4` (ab, ep - the setup rule + the load's line),
and `RUN.md` (the order mangonel -> mortar -> Paul's P40 -> the P100 host, the <= 15 min budget, the PASS per
mode). They are **not in git by design** (the plan said the drivers are not in git; they stay under that
worktree's gitignored `scratch/`), so this plan **describes** them and copies nothing. What carries into the
loads below is their hard-won behaviour, already fixed through two review rounds and recorded in
`REPORT-rc135-cardplan.md`: the on-arm log-line gate (H1), the k4c `skip_window` - the batch script claims the
cards itself, so a driver around it must claim nothing or the two deadlock (H2), a failed window entry releases
its CLAIM (M1), `main()` sweeps the mode's leftover servers (M2), Paul's GPU-1 VRAM re-check runs per arm (M3),
mortar's rocm-smi VRAM parse goes by metric NAME over all three house shapes (M-A), and a mode's combined
verdict ends on its own line (M-B). The knobs that size a run to a box (`SOLO_TOK`/`CHAT_TOK`/`READ_TOK`,
`LOCK_CLOCKS`, `DEV_EXE=`/`INT_EXE=`, `BUILD=`, `NVCC=`, `HOLDER_CMD=`, `SHARD2=`, `EXACTNESS=identity|kl|report`)
are the shape `tools/card_tests/switch_ab.py` (below) follows for the hand loads.

**`tools/card_tests/switch_ab.py`** (new with this plan) is the runner for the hand loads that toggle an
**env switch**: the rc135 `run_switch_ab` pattern, in git this time, for the 1.3.6 branches that are NOT port
branches. One arm pair, the explicit-off rule (`--off` names every off value, never unset), the on-arm
`--need-line` gate, the fixed probe set (decode solo, 2 chats, an 8K read) with the figures from the reply's
`timings` first (the server's parsed engine DONE in llama.cpp's names - the engine log never carries a DONE
line, the rc135's M3/port-batch lesson), the engine log's DONE and wall time as the said fallbacks, greedy
identity or the printed KL command (`--exactness kl --kl-cmd ...`), the card state per run
(`--gpu-state-cmd`), the row + `--results`, and `--dry-run`. The load tables' "switches: off -> on" column is
the tool's `--off`/`--on`; a load whose switches column says "none" is NOT a switch_ab load - it is a single
run checked against its PASS lines (the existing tools carry those: `save_restore.py`, `pause.py`,
`elastic_start.py`, `k4c_glm_start_batch.sh`, `mortar_pressure.sh`, `p40_sweep.sh`, or a serve + log read), or
a build-vs-build A/B run by hand - serve the before build and the after build in turn and compare (the 8-gram
suffix load MG-2, which has no runtime switch: the same shape as port_batch's shared A/B, but manual for a
branch that is not a port). One load, then:

    ./tools/card_tests/switch_ab.py <box's qwen4 cfg> --port 8091 --load MG-1 --host t4 \
        --off SAGUARO_BURST_WIDE=0 --on SAGUARO_BURST_WIDE=16 \
        --need-line 'SAGUARO_BURST_WIDE' --exactness identity \
        --exe <the 1.3.6 build dir> --read8k <an ~8K-token prompt> [--gpu-state-cmd 'python3 tools/card_tests/p40_gpu_state.py'] [--reps 2]

It prints the plan and writes nothing under `--dry-run`; a real run leaves its arms, `results.json` and
`runs.jsonl` under `--out` (default `scratch/switch-ab-<load>`) and ends on the one PASS/FAIL line.

## mangonel - 4x Tesla T4 (sm_75, CUDA 13, AVX1, llama-swap)

The production protocol: `sudo -n systemctl stop llama-swap` / start again, `/tmp/mangonel.hold`, the quiet
wait on `/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log`. The box's configs are the manager's; the
Qwen4 config below is the production shape. Loads run in the order listed; a load whose branch is still
pending merge runs after that merge lands (the state column says so).

| # | load | branch (state) | engine / config | switches: off -> on (grouped) | exactness | probes & speed | ~min | PASS needs |
|---|------|----------------|-----------------|-------------------------------|-----------|----------------|------|------------|
| MG-1 | burst-edit wide verify | q1-burst-b2 (merged #70) | saguaro-qfn / Qwen4-35B-A3B Q4_K_XL | `SAGUARO_BURST_WIDE=0` -> `=16` | identity (byte-identical at 0; the CPU unit tests pin the policy and sizing) | decode tok/s on EDIT turns (the window's point is the edit turn), + the fixed probe set | 20 | the on arm's start line carries the width (`--need-line` the branch's own); the edit-turn greedy shas match the off arm; edit-turn decode >= off within the band; no refusal, no death |
| MG-2 | suffix drafter 8-grams | q1-bs1p5-suffix-drafter (merged #51) | saguaro-ds4 (the spec code is shared by DS4/IK2/MM3; the CPU checks pinned all three - one card A/B covers the port, the other two engines are optional confirmations) | the 8-gram table on vs the base build (no runtime switch - the shared before/after A/B shape) | identity ("drafts only propose, the target's verify keeps every token"; greedy identical on the CPU checks) | decode tok/s + 2 chats + 8K read, base vs 8-gram build | 25 | the greedy shas match across the two builds; the draft counters move (`draft_n`/`draft_n_accepted` up or level); no protocol change |
| MG-3 | priority reads (metrics arm) | q1-p4-priority-reads (PENDING #29) | saguaro-qfn / Qwen4 | `SAGUARO_PRIORITY_READS=0` -> `=1` | identity (the live call site is a card-box follow-up - until then the flag arms the metrics and the reads schedule as before) | issue high/normal/low, then `GET /metrics`: the per-priority tally (tok/s, read time, queue waits) appears; the reads' behaviour is unchanged | 15 | the `/metrics` tally carries the three priorities with `=1`; the answers are unchanged vs `=0`; no scheduling change is claimed (the line says so) |
| MG-4 | prompt staging streams in tiles | q1-x13-qfn-poly-gains (PENDING #24; the general `SAGUARO_STREAM_STAGE` part - the q36 `SAGUARO_Q36_STAGED_TILES` part is the flagged block below) | saguaro-qfn / Qwen4 | `SAGUARO_STREAM_STAGE=0` -> `=1` | identity expected (staging moves bytes earlier, never chooses arithmetic) - the branch's REPORT is the arbiter; if the shas differ it joins the KL set | prompt-read tok/s (the staging's point) + the fixed probe set | 25 | the on arm's start line carries the switch; the prompt-read tok/s >= off within the band OR the load says the staging is neutral here; the greedy shas match (else KL) |
| MG-5 | serve smoke: finish reason + autotune home + PLE locked | q1-finish-length-check (PENDING #108), q1-int134b-bl38fix (merged #56), q1-ple-locked-double-count (PENDING, post-list) | saguaro-qfn / Qwen4, a batch slot | none (behaviour + log checks) | n/a (a finish-reason record and a file home) | a batch slot whose answer ends on the model's own stop token; `SAGUARO_GEMM_AUTOTUNE` on with `--session-dir`; a `--ple-io ram` start with mlock OK on a box with room | 10 | the slot's `finish_reason` is `stop` in the API and the Monitor (not `length`); `gemm-autotune.txt` lands under the session/var dir, NOT the expert profile's folder; the start prints NO over-committed "cut the PLE row cache" line when the table is locked |
| MG-6 | ik2 CPU-lane self-tune | q1-bl49-ik2-lane-selftune (merged #52; int-135 check 9) | saguaro-ik2 / the box's ik2 config (4x T4 layer split) | `SAGUARO_IK2_LANE_TUNE=0,SAGUARO_IK2_LANE_WAIT=0` -> `=1` (grouped) | identity (the lane's size is a scheduling choice; the answers the same at every size) | the trial converges to a stable size; decode tok/s solo + 2 chats; off = no change | 20 | the on arm's trial lines converge (a stable size, the a-thread-a-core-but-one floor held); the greedy shas match the off arm; decode >= off within the band |
| MG-7 | ik2 K/V relief | q1-kvp-ik2 (PENDING #107) | saguaro-ik2 / the box's ik2 config | none (the relief walks on a refused pin - no new switch) | n/a (a memory-relief walk) | a growing conversation's host K/V pin refused under RAM pressure: `Table::evict_for` walks the parked conversations' caches before the take is refused | 15 | the relief lines name what gave way and the numbers that remain; the conversation grows instead of being refused/truncated; with no pin refused every path is exactly as it was |
| MG-8 | mm3 saves under --tp | q1-bl5-mm3-saves-tp (merged #50; int-135 check 10) | saguaro-mm3 / a `--tp 2` config (2 of the 4 T4s) | none (the save/restore path) | identity (the .bin format byte-identical; the restore answers exact tokens) | `save_restore.py` at `TP_SAVE_TOK=20480` under `--tp`, `park_beside.sh` under `--tp`; a file written under `--tp` restores on a layer-split start and the reverse | 25 | the read-back line and `cached_tokens` > 0; the .bin is byte-identical across the two shapes; the restore's tokens are exact; the park pipeline runs beside decode; the control arm and the 100K exit time are the manager's (the driver prints the recipe) |
| MG-9 | ds4 expert parallel (the setup rule) | q1-ds4-ep-setup (merged #46; int-135 check 12) | saguaro-ds4 / the box's 4x T4 GGUF | the setup writes `SAGUARO_DS4_EP=1` + `SAGUARO_DS4_EP_PAIRS` | n/a (a setup rule + a load line) | `SETUP_RUN=1` runs `saguaro.py --setup`; the refused shapes (helper non-empty incl. "0", LAND's recent-default-of-32 on a GGUF, explicit RECENT) are refused AT SETUP; the engine loads with EP on | 20 | the config carries `SAGUARO_DS4_EP=1` + pairs; the load's "DS4_EP on: CUDA0 <-> CUDA1 ..." line appears; an answer comes; the speed is against the 12-03 figures (solo 12->23, 2 chats 15.7->26.4, 4 chats 16.9->31 tok/s, a 32K read ~5% slower) |
| MG-10 | ds4 dense Q6_K mat-vec | q1-x11-ds4-q6k (merged #23; "T4, P40 and the AMD builds are the manager's") | saguaro-ds4 / a Q6_K-dense GGUF (`tools/ds4/requant_q6k.py` writes it from a pack's Q8_0/BF16) | `SAGUARO_DS4_Q6K_MMV=0` -> `=1` | identity ("keeps the generic one's lane walk, dots and sums to the bit"; `ds4_q6k_mmv_test`, no GPU) | decode tok/s (the GEMV's point) + the fixed probe set; `ds4_q6k_mmv_bench` times the kernel | 25 | the on arm's line carries the kernel; the greedy shas match the off arm; decode >= off within the band (the T4 was the bind); `ds4_q6k_mmv_bench` on the box |
| MG-11 | ds4 elastic K/V on a --tp group | q1-bl20-ds4-elastic-tp (merged #44; the changelog draft's MEDIUM-1 - its line was missing, add it) | saguaro-ds4 / a `--tp 2` config, 262144 vs 1048576 ctx | `DS4_ELASTIC_CONV` on (the default) vs the pool off | identity expected (a memory take/give-back, not arithmetic) | the 262144-vs-1048576 load (a context not in use costs nothing), a 2-chat run, a 60K read, decode tok/s against `--tp` without the pool | 40 | the group qualifies (even split, GGUF MXFP4, one class - `ds4_elastic_group_test` on the CPU pins it); one GPU is untouched; a taken TP expert computes from the file; decode AND read within noise of the no-pool arm OR the line does not ship (the branch's own gate) |
| MG-12 | ds4 parks/restores off the serve thread | q1-s8-ds4-park-offthread (PENDING #9) | saguaro-ds4 / the box's ds4 config | none (a background mover into preallocated buffers) | n/a (no protocol line, no saved file changed) | a park/restore while a decode runs: the serve thread is not held | 15 | the restore answers while the decode keeps its round; the saved-conversation file is unchanged in shape; no new protocol line |
| MG-13 | ds4 K/V relief | q1-kvp-ds4 (PENDING #101) | saguaro-ds4 / the box's ds4 config | none (the relief walks - no new switch) | n/a | a growing conversation's host K/V pin refused: the relief walks the expert caches' give-backs, the parked RAM, the page cache, down to their floors, before the refusal | 15 | the relief lines carry the numbers; the conversation grows instead of being refused; with no pin refused every path is exactly as it was |
| MG-14 | GLM idle-link prefetch | q1-x8-glm-prefetch (merged #25; if the box carries a GLM config - the maya-960 curation says GLM is served on T4) | saguaro-glm / the box's GLM config | `SAGUARO_GLM_IDLE_PREFETCH=0` -> `=1` | identity ("answers change nothing by construction - a hand moves bytes earlier"; `glm_live_pf_test` on the CPU) | a resumed conversation after an idle gap: the `glm idle prefetch:` lines count passes/copies/MiB; the read's misses drop; the read time | 25 | the on arm's start line carries the switch; the prefetch lines appear beside the idle gap and NOT beside a prompt read; the resumed conversation's read is faster or level; the greedy shas match |
| MG-15 | GLM K/V give-back | q1-kvp-glm (PENDING #100) | saguaro-glm / the box's GLM config | none (the relief walks on a refused pin) | n/a | a growing conversation's K/V pin refused: the latent cache's granule pin asks the expert RAM tier's pinned pieces (`SAGUARO_GLM_GIVE_BACK=1`'s, or Windows' 1 GB pieces), the parked conversations' RAM, the checkpoints, down to their floors, and retries once | 15 | the relief lines carry the numbers; the pin succeeds after the retry or the refusal names what remained; every other path is exactly as it was |

mangonel total: ~15 loads, ~5.5 hours of card time at reps=1 (the pending-merge loads - MG-3, MG-4, MG-5's
two pending halves, MG-7, MG-12, MG-13, MG-15 - run after their merges land). The port branches' mangonel
load is the one `port_batch.py --host t4` run (above), ~2-4 hours depending on how many ports grade on t4 and
their reps.

## mortar - RX 9070 XT (gfx1201, HIP, 96 GB RAM, single-node AMD Linux)

The production protocol: the saguaro service stopped only if it was active, started only if it was. The box's
VRAM fail-fast parses rocm-smi by metric NAME over all three house shapes (`mortar_pressure.sh`'s long CSV,
`release_gate.py`'s header-name awk, `elastic_start.py`'s `--json`) - the rc135's M-A.

| # | load | branch (state) | engine / config | switches: off -> on (grouped) | exactness | probes & speed | ~min | PASS needs |
|---|------|----------------|-----------------|-------------------------------|-----------|----------------|------|------------|
| MT-1 | GLM HIP start, the 58-granule proof | q1-k4b-glm-hip-58-granules + q1-k4c-glm-hip-card (merged #40, #53; int-135 check 11) | saguaro-glm / the box's GLM Maya-L HIP config | none (the fix is in the build: each grow's own newly mapped span, split, a refused grant attributed at the granule) | n/a (a start that completes) | `tools/card_tests/k4c_glm_start_batch.sh` (the prepared batch - it claims the cards itself, so the window carries skip_window and claims nothing around it: the rc135's H2) | 20 | the start reaches ready with NO hang at the ~58th 2 MiB granule; the granule attribution lines name any refused grant; the 6404 MiB reservation line is gone or satisfied |
| MT-2 | GLM RAM tier on the registered path | q1-glm-mortar-slowload (PENDING, post-list) | saguaro-glm / the box's GLM config | none (the HIP build skips `CanUseHostPointerForRegisteredMem`; `SAGUARO_GLM_NUMA=0` still refuses) | n/a (a pinning path) | the start on mortar (one node): the tier pins through the registered path (mmap, fault-in, registration), ~MemAvailable less the headroom (~84 GB of the 96), the start heartbeat lines every 20 s (`SAGUARO_GLM_START_HEARTBEAT_S`), then `mortar_pressure.sh` beside it | 30 | the start log says registered (not the allocator); NO swap storm (the 100-400 MB/s bug is the 91 GB/69 GB shape - watch SwapTotal-SwapFree); `=0` still refuses; the start completes inside the heartbeat's narration |
| MT-3 | ik2 RDNA decode + prompt kernels | q1-bl46 + q1-bl47 (merged #45, #48; int-135 checks 7+8; ik2-hip-moe-combine PENDING #109 folds in) | saguaro-ik2 / the box's ik2 HIP config | the RDNA family grouped: `SAGUARO_IK2_RDNA_IQ=0,...=0` -> `SAGUARO_IK2_RDNA_IQ=1,SAGUARO_IK2_RDNA_PF=2,SAGUARO_IK2_RDNA_AT=1,SAGUARO_IK2_RDNA_RG=1,SAGUARO_IK2_RDNA_NV=1` (the off arm names `RDNA_IQ=0` EXPLICITLY - the L-b rule: RDNA_IQ gates rq AND rg) | the IQ rows are generic-to-the-bit where claimed (exact tokens vs the generic path); the new matrix-core bodies are KL-bounded - `tools/ik2/kl.py` judges | FIRST the HIP compile of the merged `.inc` chain (int-135 check 0 - the manager's first check); then the ctest chain (`ik2_rdna_iq_test` with `IK2_RQ_ALL=1`, the pf/at/rg tests, `ik2_kernels_test` - the IQ1_S/IQ2_XXS items pass now per H1, `moe_rows_combine`'s tolerance scales); then the engine A/B: tok/s solo + 2 chats + a long-prompt read | 45 | the HIP compile is clean; every named ctest passes on the card; the on arm's lines carry the RDNA switches; exact tokens vs the generic path where claimed, else the KL within the branch's bound; decode/read >= off within the band |
| MT-4 | ds4 decode-window fusions | q1-pr-take-4 (merged #16; the in-tree line: "the RX 9070 XT A/B of every one is owed") | saguaro-ds4 / the box's ds4 HIP config | the six fusions grouped: all `=0` -> `SAGUARO_DS4_HC_MSN=1,DS4_ROUTE_WARP=1,SAGUARO_DS4_X_EARLY=1,DS4_PUB_FOLD=1,DS4_KV_ONE=1,DS4_FIN_FOLD=1` | identity ("upstream claims the same bits, picks and bytes with them on") | decode tok/s + the fixed probe set | 25 | the on arm's lines carry the fusions; the greedy shas match the off arm; decode >= off within the band (the fusions' point is the launch count) |
| MT-5 | GLM CPU-lane pins | q1-pr-take-4 (merged #16) | saguaro-glm / the box's GLM HIP config | `SAGUARO_GLM_CPU_PIN_1S=0,SAGUARO_GLM_X3_OVERSUB=0` -> `=1,=1` (grouped) | identity expected (a core pin / a column split - residency, not arithmetic); the branch's REPORT is the arbiter | decode tok/s on the CPU-lane-bound shape (the S3 survey: all eight cores busy) | 25 | the on arm's lines carry the pins; the greedy shas match (else KL); decode vs off - the 1-socket pin is a 1-socket-box lever, so a neutral result here is a PASS with the line said |
| MT-6 | the CPU-lane levers, measured (S3) | q1-s3-9070-cpu-lane (merged #33) | saguaro-qfn AND saguaro-glm / the box's configs (one short load each) | the INFO switches on: `SAGUARO_QFN_RESIDENCY=1`, the `SAGUARO_PCIE_BALANCE` fit print, `SAGUARO_QFN_COLD_QUANT=<f>`; GLM: `SAGUARO_GLM_LANE_INFO=1`, `SAGUARO_GLM_COLD_QUANT=<f>`, `SAGUARO_GLM_MTP_LANE=1`, the bench's `multi-token rows:` line | n/a (INFO counters + opt-in diagnostics, all default off, all CPU-tested; the cold-quant levers PLAN, not apply) | the lines appear: the residency cost at the load, the pcie balance every 128th balanced window, the lane info every 2,000 lane experts, the cold-quant plan ranked by heat | 20 | every named line appears with real numbers; no answer changes (the identity probe); `docs/S3-9070-CPU-LANE.md`'s prices are checked against the box's realized split |
| MT-7 | ds4 + mm3 on the AMD build | q1-x11-ds4-q6k's AMD half + the AMD rerun | saguaro-ds4 / saguaro-mm3 / the box's AMD configs | `SAGUARO_DS4_Q6K_MMV` on the AMD build (MG-10's AMD twin) | identity (to the bit) | `tools/card_tests/amd_ds4mm3_rerun.sh` (the AMD DS4/MM3 rerun) + the Q6K MMV A/B | 30 | the AMD build serves both engines; the Q6K MMV's greedy shas match; the rerun's rows are clean |

mortar total: ~7 loads + the ctest chain, ~3.5 hours at reps=1. The port branches' mortar load is the one
`port_batch.py --host amd` run - it carries the real `idx-fp16-rope-lazy` KL (the fp16 path is HIP),
`gu-nt512`, `hy4-lend` (with the KL gap fixed or by hand), `hip-int8-prefill`, `hip-kv-graphs`,
`poly-hip-gdn-scan` (amd-only), and the `glm-hc3-deadlock` grading moved here (the exception above).

## Paul's P40 - Tesla P40 (sm_61, CUDA 12) - GPU 1 ONLY

The box's rules are the window's (above): GPU 1 ONLY, `CUDA_DEVICE_ORDER=PCI_BUS_ID`, the idle check on his
server log, the production Qwen4 stopped by pid, never his llama-swap unload API, never `systemctl`, the
GPU-1 VRAM re-check before EVERY model step, no forced reload. The 2x P40 box (issue #4's tester, a layer
split `"gpu": [0, 1]`) is a separate window if the manager opens one - `p40_sweep.sh` sweeps the split as the
unit (every card checked, a pair counts only when every card of both runs shares its state).

| # | load | branch (state) | engine / config | switches: off -> on (grouped) | exactness | probes & speed | ~min | PASS needs |
|---|------|----------------|-----------------|-------------------------------|-----------|----------------|------|------------|
| PP-1 | batched int8 mat-vec rows (Q8_0) | q1-s1-p40-qfn-rows (merged #31, FIX-FIRST discharged; the review's H-2 fixed at `b6d0a9c7e`) | saguaro-qfn / the box's Qwen4 Q8_0 config | `SAGUARO_SM61_Q8IL=0` -> on (the sm_61 default is on; `=0` opts out byte-identical) | identity (byte-wise the per-row kernel's outputs; `q8il_rows_test` pins the walk and the dot on the CPU, `mmvq_il_parity`'s Q8_0 cases the whole call on a card) | `tools/card_tests/p40_sweep.sh --only SAGUARO_SM61_Q8IL` - it does the interleaved pairs, the identity gate, the clock-state discipline and the NOISE arm; the sm_61 tables' Q8_0 cells are design defaults until this measures them | 40 | the engine says `saguaro q8 rows sm61:` on the first take and every 8192 takes; every same-state pair's on-arm hash equals its off-arm hash; the decode tok/s cells land in the sm_61 table; SIGN-SPLIT is named, not hidden |
| PP-2 | the experts' prompt products on int8 dp4a tiles | q1-s4-p40-read-path (merged #32; S4 step 2 at `9944a8562`) | saguaro-qfn / the box's Qwen4 config | `SAGUARO_MMQ_DP4A=0` -> `=1` | **KL, not identity** ("NOT bit-identical to the FP16 dequant path it replaces (different quant, different summation)... KL-bounded and opt-in... judged with `tools/qfn/kl.py`, never joins an exact arch-default table"); `dp4a_tile_parity` pins the arithmetic CPU-side | `tools/qfn/kl.py run` per arm against the FP16-dequant base + `compare`; the prompt-read tok/s (the point: the P40's read is compute-bound on FP16 dequant) | 40 | the KL is within `kl.py`'s pass rule (mean ~0.01 for summation-order; a rounding change flips only near-ties, never a confident top token); the read tok/s >= off within the band OR the switch stays off (it is opt-in for exactly this reason); other cards ignore it |
| PP-3 | the sm_61 builds | carried (the 1.3.6 tree changed the sm_61 paths: dp4a_mmq, q8il, ik2_pascal) | saguaro-qfn, saguaro-ik2, saguaro-ds4 / the box's CUDA 12 toolkit | none (a compile) | n/a | `cmake` + build for sm_61 (CUDA 12.x - the toolkit that broke 1.2.14's build); the rc135 `drv_qfn_p40`/`drv_ik2_p40` compile modes' shape | 15 | every engine builds clean for sm_61 on CUDA 12; no new warning in the edited ranges |
| PP-4 | ik2 Pascal attention rows (carried from 1.3.5) | bl37b (merged into the base - `saguaro/q1-bl37b-ik2-attn-window-on-bl23` is an ancestor; int-135 check 3 - the check is owed if not yet run) | saguaro-ik2 / the box's ik2 config, `--gpus 1` | `SAGUARO_IK2_ATTN_ROWS=0` -> `SAGUARO_IK2_PASCAL_ATTN=1` (the on arm names BOTH - `attn_rows_on()` requires both, the rc135's L10) | the off arm byte-identical vs the base; the on arm's exact tokens + the 512-token KL | `ik2_attn_rows_test` ON CARD (not CPU-only - it reads the device) + the engine A/B + `tools/ik2/kl.py --gpus 1` (GPU 1 only) | 35 | the on-card test passes; the off arm's tokens are byte-identical; the KL is within the tool's bound; the on arm's lines carry both switches |
| PP-5 | ds4 dense Q6_K mat-vec (P40 half) | q1-x11-ds4-q6k (merged #23; the P40 half of "T4, P40 and the AMD builds") | saguaro-ds4 / the box's Q6_K-dense GGUF | `SAGUARO_DS4_Q6K_MMV=0` -> `=1` | identity (to the bit) | decode tok/s + the fixed probe set | 25 | as MG-10, on the P40 |

Paul's box total: ~5 loads, ~2.5 hours. The port branches' P40 load is the one `port_batch.py --host p40` run
(it carries ds4-decode-graphs - CUDA 12.x is Paul's toolkit - plus gu-nt512's P40 pair, draft-head, basinkv,
the rope-lazy smoke, mmap-page-bound, and the basalt/strata ports the curation grades on p40).

## M2 Max Mac (Apple Silicon, Metal)

The Mac runs its own gate locally, never wrapped (release_gate's rule). The Metal half builds `maya-metal`;
the GLM pack is the Mac's served model.

| # | load | branch (state) | engine / config | switches: off -> on (grouped) | exactness | probes & speed | ~min | PASS needs |
|---|------|----------------|-----------------|-------------------------------|-----------|----------------|------|------------|
| MC-1 | the Metal spec-round / pause wire | q1-port-maya-941-metal (PENDING #93) + the mac-spec-syncs docs (merged #66) | maya-metal / the Mac's GLM pack | none (the server half is host-wide Python; the pause wire - a `PAUSE` cuts at the next token/chunk and keeps the state) | identity ("the follow-up's tokens are the uninterrupted run's: bit-identical") | the build (maya-metal) + the interrupted-request resume A/B + the slots (the Metal half's own batch); the 941 item exists for THIS class (upstream measured it on an M2 Ultra / M2 Max) | 30 | "part + rest == ref prefix: yes" per arm; the cancel's finish is right; the reuse figures show the kept prompt; the resumed answer continues with the text it would have written |
| MC-2 | the spec-min-p default on Metal | q1-minp-134 (merged #47; int-135 check 13 - "per backend") | saguaro-qfn / the Mac's Qwen4 config | `--spec-min-p` off / 0.5 / 0.7 (the sweep's arms) | identity per arm (the floor is a scheduling choice) | `tools/card_tests/minp_sweep.sh` (it reads each answer's own `timings` - predicted_per_second, draft_n, draft_n_accepted - on every backend saguaro-qfn runs on: CUDA, HIP, Metal) | 25 | the decode median + range and the draft acceptance per arm; the 2-at-once run (the batch window the t_rule floor acts on); the 0.7 default is confirmed or a better one is named for Metal |

The Mac's total: ~2 hand loads + the one `port_batch.py --host mac` run (maya-941-metal grades on mac - both
halves). `tools/check_non_linux.py` green on a Mac checkout and `macos.yml` green on push are the CI half
(int-135 check 14), not a card load. The mp5-metal-yarn parallel-decode work shipped in 1.3.4 and is not
re-checked here.

## Side: the Tesla P100 host (not one of the plan's four classes)

`q1-p100-sm60` (merged #49; int-135 check 15) owes its card runs on the P100 host - a fifth box the plan does
not name, run by `docs/P100-TESTING.md`'s own ~30-minute protocol: the sm_60 build on CUDA 12.x (`NVCC=`
required - CUDA 13 dropped sm_60; targets `strata gemm_h16_parity qsa_select_bench`), `gemm_h16_parity --bench`
ending OK with the HFMA2-vs-FP32 BENCH lines (~1.5-2x expected, below 1.0x means the switch defaults off),
`qsa_select_bench --parity` + `--bench`, then the three generate runs (FP32 reference twice as the floor, the
default once) + `tools/card_tests/p100_kl.py`'s gate (the mean KL within 1.5x the floor's, or below 1e-3 nats),
then real use. The arm fix: `SAGUARO_QSA_WARP=1|select` reaches the warp kernel on the P100; the fallbacks
`SAGUARO_HGEMM_SM60=0` / `SAGUARO_SELECT_SM60=0`. Everything here is marked "not yet run on a P100" in the
tree - this is the first-run batch. The rc135 `drv_qfn_p100` (build/kernels/kl/serve/arms modes) is the
described driver for it; the P100 host has no production protocol in release_gate's blocks (the generic window
branch runs, the VRAM fail-fast is the gate; `PROD_STOP_CMD=`/`PROD_RESTORE_CMD=` name one if the box serves).

## Side: the entries no card in the fleet can run

- **gfx90a** (the HIP build taking AMD Instinct MI200/MI210, upstream #1449): "no such card is in this fleet
  (ours is the gfx1201 RX 9070 XT), and the card check is owed" - there is no gfx90a card to run it on. The
  manager's call: a borrowed MI210 window, or the line ships on upstream's validation alone (it is recorded as
  owed either way).
- **The Windows GLM RAM tier** (upstream #1366 follow-up, `win_pin_plan.hpp`): "Not run on a card yet - the
  fleet is Linux." No Windows card in the fleet; the CPU test with a pretended budget is what stands.
- **The flagged Qwen3.6-35B-A3B / Ornith-1.5-35B intake** (q36-p2/p3/p5 + x13's staged-tile part): these
  branches carry the `qwen35moe` engine path 1.3.0 removed. They apply to 1.3.6 ONLY if the manager merges
  them and the family returns; if it does not, the branches and their card checks go. If the family returns,
  the loads are the changelog draft's flagged block's: conversation saves (SAVE/RESTORE + `--session-dir`
  read-back + RAM park/unpark), pause/priority mid-answer, pictures on by default (the CPU reader under 24 GB
  of graphics memory, the card's from 24 GB), and the prompt-MMQ staged tiles - each greedy-identity-gated
  (text stays byte-identical) except where the branch says otherwise.

## The order, and the window budget

Across hosts, the rc135 order holds: **mangonel -> mortar -> Paul's P40 -> the P100 host**, the Mac whenever
its window opens (it is not production-wrapped). Within a host, the loads run in the table order - the
fixes and the start-completeness checks first (MT-1, MT-2, MG-9, PP-3), then the exactness-gated A/Bs, then
the speed-claim pairs last (a speed figure is only as good as the card state it was measured in, and the
clock-heavy runs go after the correctness ones so a red correctness load does not burn a warmed card). The
port-branch `port_batch.py` run goes last on each host (it builds its own merged tree and measures many ports
in one window).

The budget: each load above is sized for ONE window (the rc135 RUN.md's <= 15 min budget is the per-mode
target; the loads that may run over are named - MG-11 the 262144/1048576 load at ~40, PP-1/PP-2 at ~40,
MT-3 at ~45 with the ctest chain). A window that will not fit splits at a load boundary (a load is atomic -
its two arms run back to back in one window so the card state is shared). The minutes are estimates at
reps=1; `--reps 2` (port_batch's default) doubles the measurement half of each A/B load and is the
confirmation pass for any load whose row lands near the band edge or SIGN-SPLIT.

## What each PASS needs (the cross-cutting gate)

A load PASSES when, in one window, on one card state: (1) the engine reaches ready and answers (no death, no
refusal the load did not expect); (2) the ON arm's engine log carries the switch's own start line (the
`--need-line` gate - a switch that never took effect FAILS, it does not pose as a measured result); (3) the
exactness gate the table names holds (the greedy shas match for an identity load; the KL is within the
branch's bound for a KL load - the identity shas differing is expected there and is not a red until the KL
says so); (4) the speed figure, where the load claims one, is measured in the same card state on both arms
and lands within the band OR the load says the result is neutral with the line; (5) the load's own PASS lines
above. A FAIL names itself (the house's one PASS/FAIL line, `cardrun.verdict`'s shape), and every run's
figures are in `runs.jsonl` under the run's `--out` for the table to re-read (`--report-only` where the tool
carries it).

## Left for the manager (every GPU run - nothing here was run)

- Every load above, on its box, in the order - the mangonel/mortar/P40/Mac/P100 tables and the four
  `port_batch.py` runs.
- The `port_batch.py` run itself, after #103 (`saguaro/q1-port-card-batch`) merges, with the hy4-lend
  `NUMERICS_CHANGING` fix (or hy4-lend by hand with its own `run.sh`) and the glm-hc3-deadlock grading moved
  to amd.
- The bl37b / mm3-tp control arms and the 100K/262144 exit times (the rc135's guided items - the drivers print
  the recipe, the long conversations are the manager's).
- The holder mode (the rc-vram box's `HOLDER_CMD=`) if the 1.3.6 window wants the qfn-prompt-reserve repro -
  that check is 1.3.5's (int-135 check 1) and is not re-listed here as a 1.3.6 load.
- `tools/check_non_linux.py` green on a Mac checkout + `macos.yml` on push (the CI half of the Mac class).

## Open questions (recorded, not blocking)

1. `CARD-BATCHES.md` is unreadable from this run and has no git copy (the third report to record it). The
   load IDs are the place to re-cut if the manager's copy windows the batches differently.
2. The minutes are estimates from the probe shapes and the box's known load times, not measurements - the
   first window on each box should re-time them (the rc135 RUN.md did the same).
3. hy4-lend's `NUMERICS_CHANGING` gap (above) is a port_batch.py edit the manager makes when #103 lands; this
   plan flags it, it does not make it (the tool is not in this tree).
4. Whether the GLM engine is actually served on mangonel (the maya-960 curation says yes, the rc135 drivers
   had no GLM/T4 driver) decides MG-14/MG-15; if no GLM T4 config exists, those two loads move to mortar
   alongside MT-2 (the RAM-tier box) and the give-back relief is checked there.
5. The q36 flagged block: if the manager does not revive the family, MG-4's q36 half and the side section's
   q36 loads go, and `SAGUARO_STREAM_STAGE`'s load (MG-4) stands on its own (the general Speed-section part).
6. The 2x P40 box (issue #4's tester): whether it is in the window decides whether `p40_sweep.sh` runs the
   split-config sweep (the bl5 layer-split-as-one-unit shape) beside PP-1; Paul's own box stays GPU 1 only.