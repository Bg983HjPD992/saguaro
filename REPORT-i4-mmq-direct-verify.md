# REPORT - i4-mmq-direct-verify: SAGUARO_MMQ_DIRECT on the 2x P40 split (Qwen4 Q8_0) - the verify windows never take the MMQ-direct path; the decode -4 % is the expert cache the switch's libraries cost before it is sized

Branch `saguaro/q1-i4-mmq-direct-verify`, four named-path commits over the base `ec20e9978` (saguaro/dev, 1.3.4):
`46669f94f` the finding recorded in the code, `0d5c1f87f` the sweep script's HOME fix, `5bdf29854` the manager's
card script, `3a8958a10` the SETTINGS.md row. Run unattended on a CPU-only host: no GPU was touched (no engine, no
CUDA/HIP test binary, no nvidia-smi - not even a query). The plan's measurement is a GPU run and is left to the
manager - section 5 has the script and the verdict rules.

## 1. What the plan asked, and what this run did

| Plan step | Status |
|---|---|
| Read the issue #4 comment 7498378448 (the sweep table: read +6.4 %, decode -4 % in every pair) | done (`gh api`, section 2) |
| Find whether decode's draft-verify windows (multi-row) take the MMQ-direct path when the switch is on (engines/qfn prefill/mmq + the verify path) | done - **they do not** (section 3) |
| Make MMQ_DIRECT apply to prompt reads only (or a separate switch for verify) - exact either way | the premise fails in both directions: the arithmetic already applies to prompt reads only, and there is no verify MMQ path to switch; the switch's remaining decode-time footprint is the expert cache's sizing, which is inherent to the feature (section 4). Recorded in the code (`46669f94f`) and the docs (`3a8958a10`) instead of a no-op gate |
| Card script for the manager: P40 split read@8K + dec@0/8K on/off | done - `scratch/i4-mmq-direct-verify/run.sh` (`5bdf29854`), with the `=2` arm added (a cache-fair control only on a model that asks the K-quant format; section 5) |
| No GPU runs; report + commit | this report |

## 2. The measurement being explained (issue #4's comment, 1.3.4, 2x P40 Q8_0 split)

`--only SAGUARO_MMQ_DIRECT,SAGUARO_Q8_SM60,SAGUARO_MTP_Q8_SM60`, 5 pairs, no warm, no lock-clocks; the tester's
own words: "the gather does go away. 8K reads were +5.4 to +8.8% in every pair ... But writing was slower in every
pair too: dec@0 -2.9 to -8.5%, dec@8K -1.7 to -8.5%. That's a trade-off rather than a free win here. Maybe the
draft-verify windows take the MMQ path?"  Table rows (absolute means, off | on): dec_0 52.94 | 50.76 (-4.1 %),
dec_8192 48.54 | 46.66 (-3.8 %), dec_30720 42.34 | 41.96 (-0.7 %, SIGN-SPLIT), read_8192 1000.14 | 1063.92
(+6.4 %); identity 5/5. The sweep is `tools/card_tests/p40_sweep.sh`: every run is a fresh server, the off arm
sets the switch's documented off value (`=0`, `switch_off_value()`), and dec_* / read_* come from the engine's own
summary line - the decode figures are generated tokens only, never the read's.

## 3. The finding: the verify windows never take the MMQ-direct path

The question, answered from the code at the base:

- **The verify window's experts are not MMQ.** `Verifier::record_window`'s `grouped` lambda
  (`engines/qfn/src/core/verify.cpp:2344-2357`) runs `native_expert_grouped` (the native pack's grouped kernels,
  `engines/qfn/src/kernels/cuda/iq_kernels.cu` - Q8_0 included, via its own `vec_dot_q8_0_q8_1` dp4a dot) or
  `moe_grouped_s2` (the S2 pack), reading each expert's blob at the cache slot's head through the plan's pointer
  table (`p_ptr`). No MMQ launch, gathered or direct, anywhere in the window.
- **The MTP drafter's experts are not MMQ either** (the box runs `--spec 3`): `mtp.cpp:1294` runs
  `moe_grouped_s2` over the drafter's own 512 VRAM expert blobs.
- **MMQ's only callers are the prompt engine's**: `mmq::Context::run` has seven call sites in `prefill.cpp` -
  `:2215`, `:5438`, `:5450`, `:5517`, `:5528`, `:5782`, `:5811`, all inside `Prefill`'s chunk walk / layer-split
  stage paths - plus `gemm.cu:1565` (`Gemm::native_mmq`, HIP-only, gated by the separate `SAGUARO_DENSE_MMQ`
  switch) and the bench/parity harnesses (`mmq_expert_bench.cpp:92`, `mmq_nvfp4_parity.cpp:96/204/212`,
  `mmq_qwen4_parity.cpp:85`); none is on the decode side, and `verify.cpp`/`mtp.cpp` launch no MMQ at all. The
  pointer-table path (`run_tab`, `moe_mmq.cu:322-367`) is reached only from `Context::run` with `p.tab` set, which
  only the prompt path sets (`prefill.cpp:5770-5810`, `gu.tab = &tgu` / `dn.tab = &td`).
- **`SAGUARO_MMQ_DIRECT` is read once** (`direct_mode()`, `moe_mmq.cu:710-723`; `SAGUARO_MMQ_DIRECT_LOG` once at
  `prefill.cpp:6890`, a prompt-path log) and nothing on the decode side reads it: its consumers are the prompt
  plan's per-layer `direct` flags (`prefill.cpp:1452-1468`), the cache's slot guard
  (`generate.cpp:4341` -> `expert_cache.cpp:577`) and the two kq libraries' opening (`mmq_kq_loader.cpp:152`).
- The sweep's own identity gate agrees: 5/5 identical - an arithmetic change on the decode path could not stay
  bitwise while moving tok/s by 4 %.

So "make MMQ_DIRECT apply to prompt reads only" needs no gate: it already applies to prompt reads only. There is
no "verify" MMQ path for a separate switch to control. What the switch does cost decode is section 4.

## 4. The mechanism behind the decode -4 %: the switch's libraries are sized before the expert cache

The switch's two decode-time footprints, both resource rather than arithmetic:

1. **The slot guard** (`kSlotGuard = 256`, `moe_mmq.hpp:181`; `generate.cpp:7778-7786`, `:8064`): every sized
   expert slot keeps 256 B after its blob so the prompt MMQ's down over-read lands in zeroed room. The blob stays
   at the slot head - the address decode's grouped kernels read - and 256 B a slot is ~0.008 % of a Qwen4 Q8_0
   slot. Not the mechanism.
2. **The two kq libraries open before the cache is sized - for `=1`, on every model.** The `=1` arm makes
   `mmq_plan()`'s build call `mmq::tab_fits` (`prefill.cpp:1458`, inside the `direct_mode() == 1` block at
   `:1452` - the only production caller), which asks `strata_kq_tab` whether it has the type
   (`moe_mmq.cu:356-363` -> `kq::tab_has` -> `available()` -> `open_lib()`, `mmq_kq_loader.cpp:116-154`), and
   `open_lib` opens `strata_kq` and - with `direct_mode() != 0` - `open_tab` opens `strata_kq_tab` **on every
   GPU** "before the expert cache is sized, like strata_kq's" (`mmq_kq_loader.cpp:70-78`). The Qwen4 build puts
   the pointer table in those libraries (`-DSAGUARO_MMQ_TAB_TYPES= -DSAGUARO_MMQ_TAB_KQ_TYPES=q4_k;q5_k;q5_1;q6_k;q8_0`,
   top `CMakeLists.txt:2616-2617`), so on the Q8_0 model this is how the tab is reached at all. `mmq_plan()` is
   first built during the startup sizing - `bytes_needed_impl` (`prefill.cpp:2923`) from the split's startability
   gate / chunk scan    (`generate.cpp:5703`) and the cache-reserve floor (`:7644`) - all before the caches open
   (`generate.cpp:7841`, `:8066`). Their device code is EAGER VRAM (`CUDA_MODULE_LOADING=EAGER`,
   `generate.cpp:3115-3119`; `engines/qfn/CMakeLists.txt:104-112` prices the nine instances at ~36-38 MiB a GPU
   on sm_86), and on the measured split the gate at `:5703` spends it before any sizing reads the free VRAM (a
   single-GPU flow opens them inside the sizing's own computation - the cache then steps down at `:7861-7867`
   when its allocation finds the VRAM short).

**The `=0` arm opens neither library** on this model: no K-quant format ever asks `strata_kq` (`supported()`'s
K-quant cases -> `kq_ok()` -> `available()`, `moe_mmq.cu:425-429`), and `direct_mode() == 0` never reaches
`open_tab`. So the sweep's two arms did not size the same expert cache - the on arm's is smaller by the libraries'
device code - on a box whose decode streams experts (the 32 GB RAM, page-cache-bound rig the sweep's own header
describes). That is the only code-level path by which `=1` can move decode tok/s, and it moves it exactly as
measured: reads faster (the gather is gone), decode slower (fewer resident experts, more streaming), tokens
identical (the arithmetic never changed).

**What `=2` can and cannot serve as** (corrected after review - the first draft of this report called it "the
cache-fair reference" without qualification, which is false on the sweep's own Q8_0 box): `=2` is "the guard
layout with today's gather", but it does NOT call `tab_fits` - that call sits inside the `direct_mode() == 1`
block (`prefill.cpp:1452-1458`), so `=2` reaches `open_lib` only on a model that asks `strata_kq` (a K-quant
format): there `supported()`'s K-quant cases call `kq_ok()` -> `kq::available()` -> `lib()` -> `open_lib()` with
or without the switch (`moe_mmq.cu:425-429`), and `open_tab` fires with it (`direct_mode() != 0`), so `=1` and
`=2` size the same cache and `=1` vs `=2` isolates the arithmetic at equal cache. On a no-K-quant model (Q8_0
included) `supported()`'s Q8_0 case returns true directly (`moe_mmq.cu:414`) without reaching `kq_ok()`, so
nothing calls `open_lib` at `=2`: the `=2` arm opens NEITHER library and sizes the SAME cache as `=0` (only the
256 B/slot guard differs, `moe_mmq.cu:725` -> `expert_cache.cpp:576-578`). On such a model the `=2` row adds
nothing over `=0` - the mechanism's evidence is the `=0`-vs-`=1` cache lines - and the card script's summary
flags that case. The tester's sweep ran `=0` vs `=1` only, which is why the decode delta looked like the switch's
arithmetic when it is the switch's VRAM.

What this does NOT prove: the magnitude. ~36-38 MiB is ~11 Qwen4 Q8_0 experts (~3.19 MiB a blob) a GPU - whether
that is the whole -4 % on this box is the card's answer, and section 5's script reads the cache lines to say so
per arm. On this Q8_0 box the refutation test is the `=1`-and-`=0` cache lines: if they come back EQUAL while the
decode deltas differ, the cache theory is wrong and the decode path needs another read (the identity gate should
still be identical). The `=2` row cannot refute it here - it sizes the same cache as `=0`, so its decode delta is
~0 by construction.

## 5. What changed, and the manager's card run

Commits (named paths, no attribution lines):

- `46669f94f` - `engines/qfn/include/strata/prefill/moe_mmq.hpp` (`direct_mode()`'s declaration: the arithmetic
  is the prompt read's alone; what the switch costs decode is the cache) and `engines/qfn/src/prefill/mmq_kq_loader.cpp`
  (`open_tab`'s comment: the `=0` arm opens neither library, so the `=0`-vs-`=1` A/B measures the cache beside
  the arithmetic). Comment-only; `g++ -fsyntax-only -Wall -Wextra` clean on both (the header standalone, the
  loader against `engines/qfn/include` + the CUDA 13.1 headers). Both comments' `=2` claims were corrected after
  review (FIX-REPORT finding 1).
- `0d5c1f87f` - `tools/card_tests/p40_sweep.sh`: the default `--out` was `${XDG_CACHE_HOME:-$HOME/.cache}/...`
  under `set -u`; a systemd-run unit has no HOME, so the script died at that line before `--out` was ever read
  (the tester's own report: "under systemd-run the script stops at HOME: unbound variable (line 179)"). The
  fallback is `/var/tmp/.cache`; with HOME or XDG_CACHE_HOME set nothing changes.
- `5bdf29854` - `scratch/i4-mmq-direct-verify/run.sh` (added with `-f`, the house way for scratch card scripts):
  the manager's script. One `p40_sweep.sh` run with TWO rows against the documented off value -
  `SAGUARO_MMQ_DIRECT=1` (arithmetic + cache cost) and `=2` (the guard + the gather: a cache-fair control on a
  K-quant model, a `=0` repeat on a no-K-quant one) - measuring dec@0 + dec@8K +
  the 8K read (`CONTEXTS="0 8192"`, `READ_CTX=8192`; the 30K column is dropped: it was the SIGN-SPLIT one and it
  dominates the wall time), plus the sweep's NOISE arm, identity gate and card-state pairing (30 runs at PAIRS=5).
  After the table it prints a per-arm summary from each run's engine log: the library/guard/"N of M layers" lines
  and the expert cache's slots per card (`generate.cpp:8105`'s stage line, `:7609`'s auto line) - the mechanism's
  evidence. p40_sweep.sh's flags and env pass through (`--out` intercepted so the summary knows the folder; its
  default mirrored HOME-safe).
- `3a8958a10` - `docs/SETTINGS.md`'s `SAGUARO_MMQ_DIRECT` row: the caveat (decode never runs the path; `=1` opens
  the libraries before the cache is sized, so on a cache-short machine part of the cost is decode tok/s; `=2` is
  the cache-fair reference only on a model that asks the K-quant format - the row was corrected after review,
  FIX-REPORT finding 1).

**The manager's run** (the cards serve other work - this was not run here):

```
CFG=/path/to/saguaro-qwen4-2xp40.json ./scratch/i4-mmq-direct-verify/run.sh          # add --warm / --lock-clocks as the box's state needs
```

Read the rows against each other - the mechanism's evidence is the CACHE lines, not the `=2` row: on this Q8_0
box `=2` opens neither library and sizes the same cache as `=0` (the summary flags that case), so the
`=0`-vs-`=1` cache lines carry the verdict here.

- `=1` arm's cache smaller than `=0`'s (the libraries' device code), `=1`'s decode delta ~-4 % and its read delta
  ~+6 %: the decode loss is the cache the libraries cost, the read win is the arithmetic. Exact
  either way; on this box the trade is real. The sm_61 table (`nv_defaults.cpp`'s `mj == 6 && mn == 1` entry)
  stays without `SAGUARO_MMQ_DIRECT` - its admission rule wants a switch that is faster on a P40, and a switch
  whose decode cost is VRAM the box cannot spare is not that - unless the read win is explicitly wanted at the
  decode cost.
- `=1` and `=0` arms' cache lines EQUAL while their decode deltas differ: the cache theory is refuted - stop and
  re-read the decode path (the summary also flags a library that failed to open or a cache that varies across an
  arm's runs; a DIFFERS identity row ends the question on its own).
- On a K-quant model the `=2` row is the cache-fair control: its cache equals `=1`'s and is smaller than `=0`'s,
  its decode delta ~= `=1`'s and its read delta ~= 0 - the arithmetic isolation the `=0`-vs-`=1` A/B cannot give.
- Engine log lines that say the switch is live (the summary greps them): `pointer-table K-quant prompt kernels
  from ... (SAGUARO_MMQ_DIRECT=1|2)`; `prompt MMQ reads resident experts in place (SAGUARO_MMQ_DIRECT=1): N of M
  layers` (=1 only); `+256 B guard per sized slot (SAGUARO_MMQ_DIRECT)`; per request `prompt MMQ read X of the Y
  resident experts in their slots`. `SAGUARO_MMQ_DIRECT=1 is ignored: this build has no pointer-table MMQ` means
  the build lacks the tab - rebuild, do not measure.

## 6. Tests run (CPU-only, one at a time, nice -n 19) and results

1. `g++ -std=c++17 -Wall -Wextra -fsyntax-only` on `engines/qfn/include/strata/prefill/moe_mmq.hpp` (standalone
   TU) and on `engines/qfn/src/prefill/mmq_kq_loader.cpp` (against `engines/qfn/include` + `/usr/local/cuda/include`):
   **clean**, zero warnings (g++ 14.2.0). Comment-only change; no behaviour to test.
2. `python3 tools/test_p40_sweep_disk.py` (the module pinning the sweep's default `--out`, dry runs only):
   **Ran 13 tests ... OK** - after the HOME fix.
3. `python3 tools/test_settings_doc.py` (the module pinning the SETTINGS.md rows): **Ran 5 tests ... OK**.
4. The card script off-card: `bash -n` clean; `--dry-run` over a fake config prints the two rows + NOISE plan
   (30 runs at PAIRS=5, contexts 0/8192, read 8192) and exits before the card guard; the no-CFG and
   missing-config paths fail with their messages; the summary driven over synthetic run folders: the `=0`/`=1`/`=2`
   arms group correctly (library + guard + "40 of 40 layers" + cache 1228/1194 slots vs `=0`'s 1234/1200), the
   NOISE arm reads `(unset)`, the `--warm` logs are skipped, a build without the tab is named per pair, and a
   cache that varies across an arm's runs or a library that failed to open flags the summary (exit 1) without
   touching the sweep's own rc.

Not run: no GPU test of any kind (no engine, no CUDA/HIP binaries, no nvidia-smi); no other test modules (the
plan names none and the engine change is comment-only). `prefill_mmq_tab_test` (the pointer table's bitwise gate,
sm_80+, exit 77 below) is unchanged by this work - it was the evidence the switch is exact, and the sweep's 5/5
identity re-confirmed it on the P40.

## 7. GPU tests left to the manager

1. **The card script** (section 5) on the 2x P40 split, the config's own Qwen4 Q8_0 settings
   (`--spec 3`, `--prefill-pipe auto:500`), 5 pairs, `--warm` if the box alternates states as night 2 showed.
   The verdict rules are in section 5; the summary's cache lines are the mechanism's evidence.
2. **The build check** before measuring: the engine's CMake log carries `SAGUARO_MMQ_TAB on: pointer-table MMQ in
   strata_kq_tab for q4_k;q5_k;q5_1;q6_k;q8_0` and `libstrata_kq.so` + `libstrata_kq_tab.so` sit beside the
   engine (k3's report, section 5.1 - a build without the tab makes every DIRECT run a no-op, and the summary's
   "is ignored" line catches it per run).
3. **The `=2` arm's identity gate** is the exactness proof for this task's claim: `=1` and `=2` must both read
   `identical 5/5` (the sweep's own gate; `=2` is bitwise the gather by construction, `prefill_mmq_tab_test`).

## 8. Open questions

1. **The magnitude** (section 4): ~36-38 MiB is ~11 experts a GPU - whether that is the whole -4 % on this box
   is the card run's answer. If the `=1`-and-`=0` cache lines come back equal while the decode deltas differ,
   the decode path owes another read.
2. **The libraries' dead weight**: on a Q8_0 model, `strata_kq`'s four K-quant instances are opened and never
   used (only `strata_kq_tab`'s Q8_0 instance runs). Splitting the tab library's opening from `strata_kq`'s (or a
   build list per model family) would return roughly half the cache to the `=1` arm (on a K-quant model, to the
   `=2` arm too, which opens them there as well) - a setup/loader change
   with its own A/B, not done here.
3. **The sm_61 table**: `nv_defaults.cpp`'s `mj == 6 && mn == 1` entry stays without `SAGUARO_MMQ_DIRECT` unless
   the manager's run decides the read win is worth the decode cost on the served box (the k3 report's admission
   rule: faster on a P40 AND identical tokens; this task's finding says the "faster" is reads-only on a
   cache-short box).
4. **The sweep's other two switches** (`SAGUARO_Q8_SM60` +3.9 % dec@0, `SAGUARO_MTP_Q8_SM60` ~0) were outside
   this plan; the Q8_SM60 row's dec@30K SIGN-SPLIT (2 drift pairs) may deserve the same cache-line treatment if
   the manager acts on it.
5. **The tester's other two observations** from the comment - the fresh-install disk gate's 20 GB-a-run estimate
   and the state sampling catching idle clocks - are unchanged by this work (the sweep's `--warm` and the state
   pairing already address the second; the first is the setup's sizing question).

## 9. Disclosures

- Nothing outside the worktree read, listed or written: the issue #4 comment via `gh api` (the plan's own
  command, a read of the issue the plan names), the k3 report recovered from this repo's git history
  (`git show ddbed9634:REPORT-k3-qwen4-mmq-direct.md` into `scratch/k3-report.md`, untracked). Relative paths
  only; no `cd` outside the worktree in any command run here (the card script's own `cd` resolves inside it);
  no `git stash`, no `pkill -f`/`pgrep -f`; scratch files under `scratch/` only.
- No GPU run of any kind: no engine, no CUDA/HIP test binary, no nvidia-smi (not even a query), no nvcc build
  (the two `-fsyntax-only` checks are host-compiles of comment-changed files).
- `serve/qfn_engine.py` untouched (no `engines/qfn/serve/server.py` change, so no re-extraction owed);
  `saguaro.py`, `VERSION`, `CHANGELOG` untouched; the PLAN left uncommitted per its own rule; this REPORT and
  the card script force-added past the shared `info/exclude` that names `REPORT-*.md` (line 827) and the
  gitignored `scratch/` - the house way (the plan's never-commit-REPORT rule yields to the run brief's explicit
  "write and commit it", the precedence the sibling reports recorded).
- Named-path commits (`git add` of the changed files only, never `-A`), no Co-Authored-By / Claude-Session /
  Assisted-by lines. No sub-agents.