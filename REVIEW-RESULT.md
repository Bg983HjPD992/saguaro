# REVIEW-RESULT-up-smp-1212 - review of `git diff 5e3df4a14f..HEAD` against PLAN-up-smp-1212.md and REPORT-up-smp-1212.md

**VERDICT: MERGE**

Reviewed 2026-12-12, read-only, in this worktree, relative paths only. The diff is one commit,
`339e27cf71` ("up-smp-1212: the survey REPORT ..."), and it adds exactly one file:
`REPORT-up-smp-1212.md`, 243 lines, nothing else (`git diff --stat 5e3df4a14f..HEAD` = 1 file, 243
insertions). The plan is a survey-only plan ("REPORT-up-smp-1212.md (commit it on this branch - survey
only, no code)"), so the diff carries no code, no build, no tests - the review is of the report's
factual claims against the tree and of the run's process claims, both of which check out.

## 1. The brief's checklist

- **Correctness bugs**: N/A - no code in the diff. The report's own file:line claims were spot-checked
  against the tree (section 2); every one opened here matches.
- **Feature OFF = byte-identical behaviour**: N/A - no code paths touched; `serve/qfn_engine.py` (the
  generated file) is NOT in the diff (`git diff --name-only 5e3df4a14f..HEAD` lists only the report), so
  the source+generator rule is trivially satisfied.
- **Locks / threads / stdout interleaving**: N/A - no code.
- **Tests that exercise the change**: the plan names no test module (survey only), and the run built and
  ran nothing (report section 0 and footer, consistent with the diff). Nothing to re-run; verified by
  reading instead. No GPU, no engine, no build was touched or needed.
- **No paths outside the repo**: the report names the plan's external clones (`/data/llm/ref/*`,
  `/data/llm/maya`) only to disclose they were NOT read (the run rules forbid it) and that the input
  lists were rebuilt with `gh` + `git fetch` - a disclosed, precedent-following deviation (section 0).
  The working data it cites exists under `scratch/upstream-1212/` (gitignored at `.gitignore:22`):
  `strata_prs_full.json`, `maya_prs.json`, `poly_prs.json`, the seven `prev-*.md` prior reports, and the
  `polystrata/` partial clone. No instruction anywhere in the diff points outside the worktree.
- **No secrets**: none in the report or the commit (no tokens, keys, credentials; "gh (authenticated)"
  carries no material).
- **Commit hygiene**: author Ken Sanislo, no Co-Authored-By / Claude-Session / Assisted-by lines
  (grep of the commit body: no match). Named-path force-add past the shared exclude - confirmed needed:
  `git check-ignore --no-index -v` shows `REPORT-up-smp-1212.md` matched by `info/exclude` (the shared
  `REPORT-*.md` rule at line 28, and a task-specific line at 1111), the house way (cf. `3ed8498dad`,
  verified present). `PLAN-up-smp-1212.md` is uncommitted, per the plan. Working tree otherwise clean.

## 2. Factual spot-checks of the report's citations (all opened this session, all match)

Engine (`engines/qfn/src/program/generate.cpp`): `:8395` the profile-only cap
`if (!profile.empty()) slots = std::min<int64_t>(slots, (int64_t) profile.size());` - the no-profile path
is indeed uncapped, so #9449's shape claim holds; `:8401` `kMetalAutoCacheSlots = 1500`; `:8533` and
`:8673` the per-layer `if (q > g.n_expert) q = g.n_expert;` caps; `:8566-8572` the #831 explicit-size
warning treating the profile as the ceiling; `:3915-3926` the Linux gfx12 bare-auto 16384 rule
(`o.prefill_auto_max = 16384;` at `:3924`, gated `SAGUARO_USE_HIP && !_WIN32`); `:975` `spec_min_p = 0.0`;
`:1075-1076` `mtp_q4` and `:1077-1078` `mtp_draft_vocab` fields; `:5707-5720` `SAGUARO_PEER_HOT` default
0.45 (`:5714`). `engines/qfn/include/strata/platform/host_limits.hpp:19` `kWinHipAutoChunkCap = 6144`.
`serve/models.py:109-110` `QFN_KEYS` carries no `mtp_q4`/`spec_min_p` key. `serve/loop_guard.py:51-52`
P_MIN 8 / P_MAX 2048, `:98` `LoopDetector` ("The tail's exact periodicity"), default-on per
`serve/server.py:1320` ("on unless SAGUARO_LOOP_GUARD says 0 / off / false / no"). `serve/qfn_engine.py`:
`:281-283` `BATCH_WRAP_SPILL`, `:1179` the budget wrap-up keep-slot comment, `:1351-1354` the /metrics
session files/bytes/max_bytes, `:2623-2624` the wrap-spill collect, `:2871-2904` `_held_prefix`/`_held_of`/
`_edited_prefix` (the #9452 post-fix shape), `:3938-3942` `layer_split_of` with the #665 peer-device
refusal. `serve/server.py:2661-2663` the PAUSE-keep comment and `:2969` the `PAUSE keep` write.
`src/metal/serve.cpp:57/69` `pause_keep`, `:127` `SAGUARO_METAL_SLOTS`, `:322-330`
`slot_snapshot_size/save/load`, `:531` the pause_keep gate. `src/ds4/ds4_model.cu:20` and `:20913`
`SAGUARO_DS4_GRAPHS`. `engines/qfn/src/core/mtp.cpp:709-713` and `:912` `SAGUARO_MTP_HEAD2` with the
PolyStrata origin named in the comments. `engines/qfn/src/core/verify.cpp:2454-2475` the verify-window
routing the #660 CHECK points at. `engines/qfn/include/strata/core/graph.hpp:96-101`
`GraphRegistry::record(LayerType, int n_tokens, ...)` - keyed per window as claimed.
`engines/qfn/include/strata/core/layer.hpp:545` the `--kv k8v4` hybrid.
`engines/qfn/src/kernels/cuda/native_mmvq.cu:2980-2988` `SAGUARO_SM75_Q8G` default-on, `:1279-1287` the
Pascal Q8 switches. `engines/qfn/CMakeLists.txt:24-29` SYCL mutually exclusive with CUDA/HIP,
`:1320-1325` `mmvq_multi_parity`. Negative claims verified: `engines/qfn/sycl/` absent; zero
`VHEAD_BITPLANE` hits tree-wide; `engines/qfn/src/kernels/cpu/pool_affinity_win.hpp` (64 lines) has only
group/thread affinity, zero L3/RelationCache logic; `serve/gpu_map.py` has no thunderbolt/uma/gtt labels;
`serve/response_schema.py:1` says "not constrained decoding"; `serve/frontend.py:843` logprobs without
raw token_ids.

Referenced history verified: `a9a359a738` ("Merge saguaro/q1-port-maya-941-metal into saguaro/q1-int-136
(passed review, 1.3.6)") and `d2e72e25aa` (the #1590 port) exist with those subjects; the 12-11 survey
branches `saguaro/q1-up-{strata,maya,poly}-1211` exist; Strata tip `7db50583b` is in the object store;
the Maya main gap `c3aeeefda9..b770796804` is exactly the five commits the report lists (43e682651b,
3479f4d1ba, 7dff3904f5, 6dc669a89f, b770796804), committer-dated 10:53-15:13 PST - all before the
17:00 PST window opens, matching the report's boundary note. The `saguaro/q1-port-gfx12-defaults` branch
carries the gfx12 defaults work (9169/9165) and leaves `kWinHipAutoChunkCap = 6144` untouched - the
report's "Linux gfx12 only" claim holds. The do-not-repeat claim holds: the report's 38 item numbers are
disjoint from the prior lists (9342/9285/9283/9282/9295/9333/9353/9323/9204/9372, basalt, Maya 1672),
which the prior reports in `scratch/upstream-1212/` do carry.

## 3. Findings

**MEDIUM/HIGH/LOW: none.**

**NIT-1** - `REPORT-up-smp-1212.md:21` ("absent from this worktree and from all 2236 refs in the object
store"): the object store now holds 2624 refs (`git for-each-ref | wc -l`), 1090 of them remote-tracking.
The 2236 figure was evidently taken before or mid-run - the run's own `git fetch` added the refs whose
objects it cites (`7db50583b`, `c3aeeefda9`, `b770796804` are all present now). The conclusion (the
input files exist on no ref) is unaffected; the count is stale-by-construction. No action needed; noted
so a future reader does not chase the number.

**OBSERVATION-1** - the report's footer says the force-add went "past the shared `info/exclude` that
names it"; the exclude in fact carries both the shared `REPORT-*.md` rule (line 28) and a task-specific
line naming `REPORT-up-smp-1212.md` (line 1111). The force-add was needed either way
(`git check-ignore --no-index` confirms). No action.

**OBSERVATION-2** - PolyStrata's tip `0903bdb96` is not in this repo's object store, consistent with the
disclosed `--filter=blob:none` partial clone under `scratch/upstream-1212/polystrata/` (a separate clone,
not this repo). Not a defect; the report's claim is about that clone, which exists.

## 4. GPU tests left to the manager

This run owes none (survey only; report section 4: "This run owes none"). Card-gated items for the
future ports, as the report lists them: #9436 Windows gfx1201 bare-auto A/B (6144 vs 16384, prompt tok/s
at 8K/31K + commit-charge watch); #9404 T4 A/B (`--mtp-q4 head` off/on, min-p 0.5 confirmation on the
Q8G path); #9433 Windows X3D A/B (decode window ms, CPU expert time); #9420 two-card only if EP2 is
revived; #9449 needs NO card (the sizing fix is a CPU unit test). Carried, not from this run: the #941
port's Mac batch (the M1 pair-ending-prompt T=2 gate, the KL checks, the metal ctest suite). No CUDA/HIP
test binary, engine or nvidia-smi load was run in this review either.

## 5. Tests run by this review

None - `PLAN-up-smp-1212.md` names no test module (survey-only plan) and the diff carries no code; the
brief's "run the test modules the plan names" has an empty set here. All verification was by reading the
tree and the git history, per section 2.

---

Boundary: read-only in-worktree, relative paths only, nothing outside the worktree read/listed/written,
no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`, no sub-agents, no GPU/engine/build touched, no
questions asked, this file the only write, named-path commit of this file only, no attribution lines.