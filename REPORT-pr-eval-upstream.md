# PR-eval: 14 open upstream Project Maya PRs against Saguaro (read-only pass, 2026-11-29)

Upstream `github.com/mw00/project-maya` (remote `origin`). Evaluated against **dev** (this worktree
`saguaro/q1-pr-eval-upstream` @ 363ffd72d, VERSION 1.2.5-dev, merge-base with upstream = `1016876a3` v1.1.78)
and against the intake branch **`saguaro/q1-u84a-merge`** @ 788ef1d17 ("Merge upstream Project Maya v1.1.84 into
Saguaro dev", 143 files vs its first parent, upstream head = `de96dcbf6` v1.1.84). `origin/main` = `05cb38267`
(v1.1.84 + a CHANGELOG line). `fc4a64c6` (v1.1.85, the base of #1256/#1369/#1370) is **not in our object store**.

**State of all 14**: every one is OPEN, none merged, none a draft, none has a formal review
(`reviewDecision` empty, `review_comments` 0), 0-3 issue comments. None of the 14 fixes is in upstream main:
`snap_tokens.size() > reuse`, `spares_coming`, `dsa_indexer`, `DS4_KEEP_CANCELLED`, `MXFP4_WMMA_FP8`,
`LINK_PICK`, `HY4_RMS_SPLIT`, `HY4_HC_SPLIT`, `kCombS`, `ckpts[c].img`, `tp_own_`, `layer-split` all absent from
`origin/main`; upstream main still has `unsigned seen = gen_.load()` (`hy4_tp.cpp:118`) and the unguarded
`lane->parallel_for(np * 3, ...)` in `streamed_pipe` (`hy4_model.cu:7490`). None of the 14 numbers appears in
`docs/triage/TRIAGE-upstream-prs-20261124.md`, the last recorded triage pass (`docs/UPSTREAM.md` §7, #1236).

## Method (all read-only; nothing built, no server, no GPU)

- `gh pr view <n> -R mw00/project-maya --json ...` -> `scratch/prs/pr<n>.json` (+ `.body.md`);
  `gh pr diff <n> -R mw00/project-maya > scratch/prs/pr<n>.diff`; `gh api repos/.../pulls/<n>` for base/head/updated.
- `git apply --check scratch/prs/pr<n>.diff` (dev worktree) and the same against the **committed** u84a tree
  through a scratch index: `GIT_INDEX_FILE=scratch/prs/idx-u84a git read-tree saguaro/q1-u84a-merge` then
  `GIT_INDEX_FILE=... git apply --check --cached ...` (script: `scratch/applycheck.sh`, results in
  `scratch/apply/<n>.{dev,u84a}`). Using the committed tree rather than the u84a worktree on purpose: that
  worktree (`../saguaro-q1-u84a-merge`) is mid-review with 41 uncommitted entries.
- Per-hunk truth with GNU fuzz: `scratch/hunkcheck.sh <n>` copies each PR's target files from a tree into
  `scratch/tmp/<n>/<tree>/` and runs `patch -p1 --dry-run`, which names the failing hunks.
- Code shape: `git grep`/`grep -n` on dev, `git show saguaro/q1-u84a-merge:<path>` and
  `git grep <ref> -- <path>` for u84a, `git show origin/main:<path>` for upstream.

**Tests run: none.** The plan names no test module and forbids builds, servers and GPU use; the only programs
run were `git`, `gh` and `patch`. Every "it compiles / it is exact" line below is the PR author's claim plus a
read of our tree, not a measurement by us.

**Our live profiles and cards** (README:64-69, 277-284; `docs/DIVERGENCE.md`:13-15, 99-106, 225-231;
`configs/*.json`), because "does it happen on our box" is asked per PR: 4x Tesla T4 (sm_75, reads power-capped at
70 W/card) on 2x Xeon E5-2660 v2 (AVX1, two sockets) running QFN, GLM (`--parallel`, `SAGUARO_GLM_MULTI_CKPTS=1`,
`SAGUARO_GLM_KDA_GRAPH=0`, 8 conversations to 262K) and Hy4-Flash Maya-S `--tp 4`
(`configs/Hy4-Flash-Maya-S-IQ2_S.json`); Inkling 2 Mini `--tp 2` on two T4s (72.3 tok/s, README:280); an RX 9070
XT (gfx1201, HIP) running DeepSeek (`--ssd-cache auto`) and QFN; a Tesla P40 (sm_61). Our own engines/features
that collide with these PRs: `SAGUARO_DS4_KEEP_READ` (keepread, P124k/P124u), our GLM slot/elastic work, and
`tools/saguaro/rename_upstream.py` (`MAYA_*` -> `SAGUARO_*`), which is why **every** `docs/SETTINGS.md` hunk in
this pass fails `git apply` - by design, not by divergence.

---

## #1335 - glm: a reset drops the snapshot past the reused prefix (a cancelled fresh prompt leaked into the next request)

**Changes**: one file, `src/program/generate.cpp`, +12/-0. After `prep_prompt` has decided `reuse` and called
`ckpt_drop_past(reuse)`, it clears `snap_tokens` / `snap_in_slot` whenever the saved snapshot reaches past `reuse`,
so a model reset cannot leave the previous conversation's snapshot standing over cells the new prompt rewrote.
Base `810e54ed` (v1.1.83), head `a1174d6a`, updated 2026-11-27, mergeable clean, no reviews, 0 comments.

**Applies? Yes, with a one-line context shift.** Same code in our tree: `src/program/generate.cpp:2054`
`if (reuse == 0) model.reset();` and `:2058` `ckpt_drop_past(reuse);`, with `snap_tokens` / `snap_in_slot`
(:1376, :1414) restored at :2011 and nothing clearing them between the reset and the drop. `git apply --check`
fails on both trees because the hunk's 3rd context line is upstream's ablation block
(`if (abl_flip && reuse == 0) snap_tokens.clear();`) and our `generate.cpp` carries no ablation at all (0 hits for
`abl_`/`ablate`); `git apply --check -C1` passes and `patch -p1` lands at :2056 (dev) / :2055 (u84a) with fuzz 2.

**Worth it? Yes.** Our live GLM profile is multi-conversation with snapshots, slots and checkpoints on four T4s,
and our server ends a read on client disconnect (`serve/test_stop.py`, `serve/test_lost_read.py`). The leak needs
only a fresh prompt below the prompt path's minimum (8 tokens one GPU, 32 split) cancelled before `snap_at` - then
that conversation's next request passes `snap_ok`, restores a stale snapshot and reads another client's words as
its own start. Answers change only in the case that leaked, so it is exact for everyone else.

**Verdict: TAKE NOW** (port the 12 lines after `generate.cpp:2058`). Risk: low, no new setting, no kernel. Carry
the author's caveat into the 1.2.5 notes: a slot written by an affected build can still hold the leaked state, so
clear the GLM slot folder after the update on servers where cancelled reads are common.

## #1347 - glm: a missing spare waits for its demotion in flight (fixed moves halved the VRAM pool)

**Changes**: one file, `src/core/glm_fast_path.cu`, +11/-0: step (3) of `fast_boundary` counts this layer's drains
already in `F->draining` and lets that many missing spares wait instead of demoting another resident per boundary
(fixed moves retires a drain n boundaries later, so one refill cost n demotions and a tight pool settled half
full: 254 of 599 slots, ~10% slower decode). Base `05cb3826` (v1.1.84), head `6d10c0d0`, updated 2026-11-28.

**Applies? Mechanically yes, semantically no.** `--check` fails (context only) and `patch -p1` lands with fuzz 2
at our `:6671` (`for (int j = 0; j < gf::kSpares; ++j)`, drains at :6642-6663) on both trees. But the bug lives in
**fixed moves**, which we never carried: `grep -rn fixed_moves src` = 0 hits, and `docs/DIVERGENCE.md`:125 records
"Upstream's GLM 'same answers on every start' was **not ported**: it needs four earlier upstream mechanisms ...
and costs prompt reads". Upstream measured every tier counter identical to unpatched with `FIXED_MOVES=0`.

**Worth it? No.** On our build `glmfast::fixed_moves` does not exist, so the drain schedule that bleeds the pool
cannot run. The 15% decode figure is sm_75 (3x 2080 Ti) - right hardware, wrong mechanism.

**Verdict: SKIP.** Risk: none. Re-open only if same-answers is ever ported (then this comes with it for free).

## #1371 - hy4: fix three tensor-parallel thread-safety bugs

**Changes**: 6 files, +955/-5: `src/hy4/hy4_tp.cpp` (a `Summer` helper starting after the first dispatch read
`seen = gen_.load()` and skipped generation 1 -> a permanent deadlock), `src/hy4/hy4_model.cu` (`x16_multi`,
`x16_made`, `x16_ld`, `x16_T`, `x16_k` moved out of `Model::Impl` into `Gpu` beside `gp.xh16`; `kv_load_mu` around
`kv_spill_on_plan` / `kv_host_rows` / spill-file setup / `info.push_back` so concurrent `load_layer()` threads do
not race on pinned allocations), plus `CMakeLists.txt`, `.github/workflows/tests.yml` and the new CPU-only
`tests/hy4_tp_summer_test.cpp`. Pure bugfix, no knobs. Base `05cb3826`, head `1ecc6bb4`, updated 2026-11-29.

**Applies? On u84a cleanly, on dev only the `hy4_tp.cpp` half.** dev: `hy4_tp.cpp` + the new test file apply,
while `.github/workflows/tests.yml` (at :55) and `CMakeLists.txt` (at :266) fail for want of context, and in
`hy4_model.cu` 4 of 10 hunks fail - hunk 1 moves the `x16_*` fields that do not exist in our dev at all (grep: 0
hits), hunks 8-10 are the spill/`caches()` sites that arrive with v1.1.79-84. u84a: all 10 hunks land (offsets
+1..+84), CMake at :249, tests.yml clean. Our still-unfixed anchor is `src/hy4/hy4_tp.cpp:118`.

**Worth it? Yes, highest of the pass.** Hy4-Flash Maya-S `--tp 4` on four T4s is installed live
(`configs/Hy4-Flash-Maya-S-IQ2_S.json`, README:67), which is exactly the run these races need: the `Summer` one is
a hang of the engine at first use/restart, the `x16_*` one risks reusing another rank's stale FP16 conversion
(wrong answers, no symptom), and the `load_layer` one risks heap corruption and multi-GB pinned leaks with KV
streaming on a two-socket host.

**Verdict: TAKE - with the u84a intake** (it is clean there); take the `hy4_tp.cpp` half on dev now if we ship
before u84a lands. Risk: low; adds a CPU-only CI test.

## #1355 - maya-hy4: HY4_PP with HY4_STREAM_PIPE - the streamed experts' copies take the lane's lock

**Changes**: one file, `src/hy4/hy4_model.cu`, +10/-6: `streamed_pipe`'s `fill` entered the CPU lane
(`lane->parallel_for`) without `pp_lane_mu`, so with `HY4_PP=1` + `HY4_STREAM_PIPE=1` both stage threads ran the
lane's pool at once - a SIGSEGV ~5 s into the first >=2-chunk prompt, or a hang (620 s, both GPUs idle). The fix
takes the same lock the one-pass path already takes. Base `05cb3826`, head `4d1e6bc4`, 1 comment.

**Applies? Not on dev, yes on u84a.** Our dev has no `HY4_PP` / `pp_live` / `pp_lane_mu` / `streamed_pipe` at all
(grep: 0), so `--check` fails there; on u84a it applies unchanged. In u84a the other lane entries are already
guarded (`:7532`, `:7867`) and `streamed_pipe` (u84a `:7561`, upstream `:7490`) is not.

**Worth it? Not on our current setups.** Both switches are opt-in and off by default (u84a `hy4_model.cu:7551`
"off by default", `:9292` for `HY4_PP`), our shipping hy4 config sets neither, and the crash needs a pipeline
split across two GPUs plus a long prompt. Answers unchanged, and the lock is only taken while `pp_live`.

**Verdict: LATER - take it inside the u84a intake as cheap insurance** (10 lines, inert when PP is off). Risk:
none for us today; note the author's own open finding - with both switches on, the answer is not the one
`HY4_STREAM_PIPE` alone gives - so we must not advertise that pair (and should not enable it in a config) until
upstream explains it.

## #1337 - Prompts: the DSA indexer's score + select in one pass, same cells

**Changes**: 6 files, +955/-5: the DSA prompt indexer (`dsa_score` + `dsa_select`) replaced by one call
`glmb::dsa_indexer` at the `glm_prefill.cu` site, kernels in two **new** headers
`src/kernels/cuda/glm_prompt_dsa.cuh` / `glm_prompt_dsa_engine.cuh`, declarations in
`include/maya/kernels/glm_batch.hpp`, implementations in `src/kernels/cuda/glm_batch.cu`, two `docs/SETTINGS.md`
rows, `MAYA_GLM_PROMPT_DSA=0` reverts, `MAYA_GLM_PROMPT_DSA_CHECK=n` self-check. Measured +12% at 500K context on
one CMP 170HX (sm_80); claims bit-identical scores, cells and `n_sel`. Base `810e54ed`, head `50b962e9`, mergeable
state "unstable", 1 comment.

**Applies? Partially, and the failing part is the only hook.** Both trees: the two new headers,
`glm_batch.hpp` and `glm_batch.cu` apply (batch.cu hunk 2 at our `:2441`, -13); `docs/SETTINGS.md` fails (rename
layer); the `src/core/glm_prefill.cu` hunk **fails on both trees** - our call site is
`src/core/glm_prefill.cu:2766-2768` inside our restructured prefill and reads `V.state + V.dsa_pool` where
upstream reads `state_ + dsa_pool_`. So it is a hand port of ~10 lines plus two new hot headers to carry.

**Worth it? Nothing on our cards.** The kernels are `__CUDA_ARCH__ >= 800` only and the PR states they are "never
taken before sm_80, on HIP, for another indexer shape". We are sm_75 (4x T4), sm_61 (P40) and gfx1201 (9070 XT),
so the new path never runs here; the gain is invisible and the divergence is real (in a file we already diverge
in, and whose decode-side sibling #1231 the previous triage ranked first).

**Verdict: SKIP** (re-triage the moment an sm_80+ card joins a box; then take #1231's sibling first). Risk of
taking: pure carrying cost.

## #1310 - maya-hy4: hc_fin in two passes over more of the GPU

**Changes**: one file, `src/hy4/hy4_kernels.cu`, +96/-0: `hc_fin` split into `hc_fin_a_kernel` (grid (4,T) of 4
warps, each warp's square-sum aside) + `hc_fin_b_kernel` (reduce, norm, int8 round), default on via
`HY4_HC_SPLIT`, "same products and sums in the same order: the same bits". Numbers: V100, decode 60.0 -> 60.6
tok/s (+0.8%). Base `8c9914df` (between v1.1.83 and v1.1.84), 1 comment.

**Applies? Cleanly** on dev and u84a - our `hc_pre` is `src/hy4/hy4_kernels.cu:2625` with the single-kernel launch
at :2644, and every helper it uses (`kMaxM`, `kHcBlocks`, `sigmoidf_`, `warp_sum`, `ld_l2`) is here.

**Worth it? Marginal, and unsafe as written for our run.** Two problems: (a) the gain is a V100 (80 SMs) number;
our Hy4 is four T4s (40 SMs each) under `--tp 4`, where a decode window already spreads across the rank's SMs and
the T4 reads are power-capped at 70 W/card (`docs/DIVERGENCE.md`:13-15) - two extra launches per call are as
likely to cost; (b) its scratch is `static float* wsum` + `static int wsum_T`, one process-wide pointer that is
`cudaFree`d and re-`cudaMalloc`ed as `T` grows, while this very file's rule for scratch is a mutex-guarded buffer
per device keyed on `cudaGetDevice()` (`hc_cnt_buf` :717, `hc_part_buf` :736). Under our live `--tp 4` that means
a device-0 buffer handed to a device-3 stream (a T4 pair has no peer access) and a free racing other ranks'
launches - the same class of bug #1371 is fixing two files away.

**Verdict: SKIP as-is.** Re-take only with the scratch moved onto `hc_part_buf`'s per-device allocator and a T4
`--tp 4` measurement (identity + decode). Risk if taken blind: illegal memory access / wrong results on our
shipping multi-GPU config, on by default.

## #1312 - maya-hy4: rmsnorm of a few rows in two passes over more of the GPU

**Changes**: one file, `src/hy4/hy4_kernels.cu`, +49/-0: `rms_a_kernel` (grid (4,rows) of 2 warps) +
`rms_b_kernel` for `rows <= 32`, on by default via `HY4_RMS_SPLIT`, "the same sums in the same order: the same
bits". No speed number given beyond the sibling PR's. Base `8c9914df`, 1 comment.

**Applies? Cleanly** on both trees (our `rmsnorm` :2609, `rms_kernel` launch :2614).

**Worth it? Not proven, same hazard.** Its scratch is again a plain `static float* wsum` (one device, one device's
pointer, no lock) in the file whose house rule is per-device buffers; called from every rank's thread in our
`--tp 4` profile. Upstream gives no gain figure for this one at all.

**Verdict: SKIP** with the same re-take condition as #1310 (per-device scratch + a measured T4 number). Risk: as
#1310.

## #1316 - maya-hy4: attn_combine stages the chunks' maxima and sums once a block

**Changes**: one file, `src/hy4/hy4_kernels.cu`, +34/-8: `attn_combine_kernel` stages each chunk's max and sum into
`__shared__ float s_m[128], s_l[128]` and takes each chunk's factor once per block instead of every thread walking
`base[c*514]` twice; `used <= 128 && blockDim.x >= 128` or the old code, "the same values in the same order: the
same bits". Base `8c9914df`, head `683b8d9a`, updated 2026-11-27.

**Applies? Cleanly** on both trees (our kernel `:1372`, launched with `blockDim 512` at :2766 - so the fast path
is really taken for us).

**Worth it? Small, real, cheap to check.** No allocation, no new static, no setting: unlike #1310/#1312 it adds no
cross-device state, so our `--tp 4` run is not at risk from the change itself; it removes redundant global reads
in a per-layer attention combine on a 40-SM card, where those redundant reads are relatively more expensive than
on a V100.

**Verdict: LATER** - take it after a T4 identity spot check + a decode A/B (`docs/UPSTREAM.md` §6 gate), and a HIP
syntax check for form's sake (Hy4 has never run on our AMD card). Risk: low.

## #1345 - DeepSeek: a prompt read that a STOP ends keeps what it read (`MAYA_DS4_KEEP_CANCELLED`)

**Changes**: 6 files, +340/-10: a new pure-CPU header `src/ds4/ds4_keep_cancelled.hpp` (`PartWay{at,need}`,
`part_way_resumes`, `part_way_cuts`, `RunPace`, `stop_cuts_now`, `pics_at`) + `tests/ds4_keep_cancelled_test.cpp`
(registered in CMake and tests.yml) + 15 hunks in `src/ds4/ds4_main.cpp` + a `docs/SETTINGS.md` section. A STOP
now ends the read through `Model::set_yield` at a chunk and keeps the conversation part way through the prompt; a
later prompt may continue it only when its read reaches the stretch the stopped read was planned to (`MAYA_DS4_PROMPT_SKIP`
means the layers 20-39 never saw the rows near the stop), and a part-way state is never checkpointed, marked or
slotted; a run that cannot end at a chunk is cut short after max(20 s, 2.5 x pace). Base `05cb3826`, head
`ce1e5f66`, mergeable "unstable".

**Applies? 11 of 15 `ds4_main.cpp` hunks; the 4 that fail are ours.** Both trees: the new header, the new test and
CMake apply (tests.yml only on u84a - it fails on dev), the include hunk lands at our `:23` on dev and exactly on
u84a, hunks 2/4/5/8-15 land with offsets; **hunks 3 (slot_put), 6, 7, 11 fail** - exactly the reset / checkpoint /
stopped-read block we rewrote - and `docs/SETTINGS.md` fails on the rename layer. Reason: we already ship the same
feature, differently -
`SAGUARO_DS4_KEEP_READ` / `_STEP` at `src/ds4/ds4_main.cpp:758-767`, the landing at :1855-1888 ("keepread (P124k)",
`keep_word` in READY) and the server side `serve/server.py:1599` with `serve/test_priority.py`,
`serve/test_stop.py`, `serve/test_lost_read.py`.

**Worth it? Only one idea of it.** Both features answer "what does a stopped read keep"; ours keeps the deepest
*whole* stored state (piece end, keep checkpoint every 8192 tokens, restore point) and reports it as the DONE's
`reused`, theirs keeps the exact stop token as a state that only a same-stretch read may continue. What ours does
*not* have is theirs' `m.set_yield(stop_now)`: we treat a run stopped mid-flight as unusable (`const bool mid =
!ok;`, :1863) and fall back to the last stored point, while ending the run at a chunk boundary would make the
state it stopped at usable at all. Taking the PR wholesale would give DS4 two overlapping keep semantics and
change the READY/DONE protocol our server already negotiates by the `keepread` word.

**Verdict: SKIP the PR**; carry one item out of it - port "a STOP asks for a yield at the next chunk" onto our
keepread as our own topic branch and measure whether the landing deepens past the 8192-step point. Risk of taking
it: protocol and semantics collision with tested behaviour.

## #1334 - GLM: conversation checkpoints for prompts with pictures - the state's img hash

**Changes**: one file, `src/program/generate.cpp`, +23/-15: `struct Ckpt` gains `uint64_t img`, `ckpt_keep` stamps
`img_hash(p)`, and the four matchers (single-path checkpoint select, the cancelled read's kept checkpoint, the
multi-conversation context picker, the CKPT_TURN dedupe) require it, replacing the blanket
`cur_img_pos.empty()` refusal that kept no checkpoint of any prompt with pictures (their 4x 3090 case: 56 full
re-reads in 23.5 h, ~70 min of GPU). Base `810e54ed`, head `cd27daaa`, mergeable "unstable", 1 comment.

**Applies? 3 of 9 hunks on both trees - a real port, not a rename.** Land: the `Ckpt` struct (our :1789),
`ckpt_marks` (our :1823, hunk at :1826), `ckpt_keep` (our :1903, hunk at :1917). Fail: the doc hunk, the checkpoint
select (our :2002 - upstream's line ends `&& !abl_flip`, and our file has no ablation), the CKPT_TURN block
(our :2066), the cancelled-read keep block (our :2272-2300, our own
`SAGUARO_GLM_KEEP_CANCELLED`/`_EXACT` code), and the multi-context picker (our :3764, upstream's `abl_same` block).
`img_hash` and `kNoImages` are already ours (:1377, :1398), so the port is mechanical but has to be done by hand in
the two blocks we changed.

**Worth it? Conditionally.** Our GLM does read pictures (`vision-glm`, `saguaro.py:117`/`:3886`, the engine's
`cur_img_pos` / `img_hash`), and today a picture conversation keeps no checkpoint, so an edited or re-sent turn
re-reads everything. It is answer-neutral by construction: a hash mismatch refuses the checkpoint and reads from
token 0, as now. But no GLM-with-pictures profile is in our live stack today, so the gain is a forecast.

**Verdict: LATER** - port by hand after u84a lands, with a picture-heavy session measured on our four T4s. Risk:
medium; the img-hash rule must match the snapshot's exactly, and the hunks that fail are precisely the matchers we
diverged in.

## #1370 - ling: add opt-in `--tp` multi-GPU tensor parallel + disjoint VRAM experts

**Changes**: 8 files, +1172/-224, 4 commits: `CMakeLists.txt` (link `src/hy4/hy4_tp.cpp` into `maya-ling`),
`src/hy4/hy4_tp.cpp` (`Summer::windows_solo(true)` up to 16384 floats in mode 0),
`src/kernels/cuda/glmd_dec.cu` (`hpw = 1` shared-memory attributes so `glmd::mla_dec` serves `H % 8 == 0`), and
`src/ling/{ling_kernels.cu,.cuh,ling_main.cu,ling_model.cu,ling_model.hpp}`: sliced KDA/MLA/dense weights,
disjoint per-GPU MoE experts (`tp_own_`), `tp_bcast_*` / `tp_master_allreduce` / `tp_slave_allreduce` kernels and
mapped-PCIe zero-CPU-sync signalling, `glmd::mla_dec` fallback for `H < 32`, `LING_TP_DIRECT_OFF=1` opt-out.
`--layer-split` default unchanged. Base `fc4a64c6` (**v1.1.85**, not in our objects), head `d908b67f`.

**Applies? Nothing on dev; on u84a everything except the glmd file.** dev has no `src/ling` at all. u84a: every
`src/ling/*` hunk, `hy4_tp.cpp` and CMake apply; `git apply` stops at
`src/kernels/cuda/glmd_dec.cu: does not exist in index` - our tree carries **no** `glmd_*` files
(`git ls-tree -r HEAD | grep -c glmd` = 0), which `docs/DIVERGENCE.md`:128-130 records on purpose ("Upstream's GLM
tensor parallel ... is built on glm-dsa code we do not carry"). Related gap worth flagging to the u84a review: the
committed u84a tree cannot build `maya-ling` for the same reason (`CMakeLists.txt:1141` links
`src/kernels/cuda/glmd_dec.cu src/kernels/cuda/glmd_batch.cu`; `src/ling/ling_model.cu:14-15` includes
`maya/kernels/glmd_batch.hpp` / `glmd_dec.hpp`), and the in-review worktree is adding exactly those files
(`A src/kernels/cuda/glmd_batch.cu`, `A src/kernels/cuda/glmd_dec.cu`, `A include/maya/kernels/glmd_{batch,dec,fast}.hpp`).

**Worth it? Not now.** Ling-3.2-air arrives as upstream code only: no Saguaro config, no docs page, no serve
wiring; our live multi-GPU decode is ik2 `--tp 2` and hy4 `--tp 4`. It is opt-in and claims 100% bit-exact token
ids, but the measurement is RTX 5080 + 4060 Ti (sm_120 + sm_89, mapped-PCIe) - sm_75 is unproven, and mapped-PCIe
direct signalling across a 2-socket E5-2660 v2 host is precisely the thing that faults on older platforms (the
history in `src/mm3/mm3_link.cuh`'s header, #1100).

**Verdict: TAKE WITH u84b (Ling)** - only as part of shipping the engine, after the glmd gap is closed, with a T4
run and the same-answers check. Risk: high if taken blind (1.2K lines of new cross-GPU machinery on untested
hardware); low if it travels with the engine.

## #1369 - ling: add `--layer-split N0,N1[,...]` for manual multi-GPU layer counts

**Changes**: 3 files, +35/-5: `ling::Options::layer_split`, `--layer-split` parsing + usage text in
`ling_main.cu`, validation (`size == ngpu`, each >= 1, sum == `n_layers`), consecutive `[l0, l1)` ranges per GPU
and a `ling layer-split:` log line. Default unchanged. Base `fc4a64c6` (v1.1.85), head `572b04c9`.

**Applies? Yes on u84a** (`git apply --check` rc=0; nothing on dev - no `src/ling`).

**Worth it? Only with Ling, and weakly.** Its use case is mixed-VRAM or asymmetric rigs; our T4s are identical,
and the PR's own table shows the non-default splits mostly *worse* than the default (122.1 / 200.2 vs 196.9 tok/s
prefill, decode down in both).

**Verdict: TAKE WITH u84b (Ling)**, bundled with #1370. Risk: trivial (validated sizes, default path untouched).

## #1243 - DeepSeek: default to BF16 W4A8 prefill on supported RDNA4

**Changes**: 3 files, +369/-54, 8 commits: `src/ds4/ds4_gguf.cu` (`fp8_wmma_mode()`,
`mx_set_fp8_wmma_kernel<..., BF16, ...>`, the `set_gate_up` / `set_down` dispatch), `tests/ds4_gguf_test.cu`, a
`docs/SETTINGS.md` row. On HIP gfx1200/gfx1201 an unset `MAYA_DS4_MXFP4_WMMA_FP8` now means mode 2: E4M3
activations with power-of-two E8M0 scales per 32 values and **BF16** inputs / BF16 SwiGLU intermediate for paired
MXFP4 experts; `0` = the old FP16 matrix path, `1` = FP8 with amax/448. Base `53885cef` (v1.1.82-83 range), head
`031c024b`.

**Applies? Every source and test hunk, both trees** (offsets -152/-177 with fuzz; our anchors: `tc_ok()`
`src/ds4/ds4_gguf.cu:1167`, `mx_role()` :1500, `set_gate_up` :1884, `set_down` :1949; the test file lands with -2
to -427 offsets). Only `docs/SETTINGS.md` fails (rename layer), and the new setting needs
`tools/saguaro/rename_upstream.py` to become `SAGUARO_DS4_MXFP4_WMMA_FP8` (+ the `MAYA_` alias).

**Worth it? Yes for the AMD box, but it is not answer-neutral.** The gate is literally our card - `gcnArchName`
`gfx1200`/`gfx1201` - and DeepSeek runs on our RX 9070 XT (`docs/DIVERGENCE.md`:225-231). Against that: the
BF16->E4M3 change moved 2.81% of gate/up FP8 codes and 1.73% of SwiGLU codes, "natural continuations differed and
decode moved both ways", and the author states "this small screen does not establish a model quality or throughput
gain"; the +13% prefill figure is a fork's mode-1 prototype, not this default. It is **on when unset**, on a card
we ship configs for.

**Verdict: TAKE WITH CARE - take the code, not the default**: land it opt-in (`SAGUARO_DS4_MXFP4_WMMA_FP8=0` in
our AMD config, or `2` only after a KL run of the DeepSeek quant we actually run on the 9070 XT), matching
`docs/UPSTREAM.md` §6 ("where upstream changes answers: KL ... opt-in if it fails our bar"). Risk: an unmeasured
answer change as a silent default; plus the new kernel's non-HIP branch compiles to `__builtin_trap()`, so our HIP
syntax check and `tests/ds4_gguf_test` must both run before it is trusted.

## #1256 - Two GPUs: a pair without peer access takes the shorter wait, timed at load (`MAYA_LINK_PICK`)

**Changes**: 3 files, +130/-4, 4 commits: `src/mm3/mm3_link.cuh` - a pair with no peer access used to take the
driver's copy wherever its test copy passed; now the driver's copy and the pinned-host-memory path are both timed
at load on a chain of the engine's own size and the shorter wait wins (`MAYA_LINK_PICK=driver` = today; a peer pair
keeps its priority and is not timed), plus the `docs/SETTINGS.md` and `docs/INKLING2.md` lines. Answers unchanged
(same bytes on both paths; six races, 512 tokens, identical). Base `fc4a64c6` (v1.1.85), head `70d259e9`, 3
comments, updated 2026-11-29.

**Applies? Source yes, docs no - both as expected.** `git apply --check` on `src/mm3/mm3_link.cuh` passes on dev
and u84a (our header's own comment still says "a pair without peer access takes the driver's copy, tested the same
way" - the text it replaces); `docs/INKLING2.md` and `docs/SETTINGS.md` fail (our wording/names).

**Worth it? Yes - it is our live config.** `mm3_link.cuh` is exactly what our `saguaro-ik2` two-GPU split uses
(`src/ik2/ik2_main.cu:30`, `:7715`) and Inkling 2 Mini `--tp 2` on two Tesla T4s is an advertised, live profile
(72.3 tok/s, README:280). T4s have no NVLink and our host has two sockets, so we are the pair that falls to the
non-peer choice; upstream measured 67.7 -> 71.4 tok/s (+5..8%) decode on an asymmetric no-P2P pair with the same
answers. Caveats from the PR itself: tested only on Windows/CUDA sm_120 + sm_89, "not tested: Linux; HIP; a pair
with peer copies", and it adds a timed chain to load.

**Verdict: TAKE NOW** (small, exact, one file, our shipping profile), then measure a 2x T4 ik2 race here with the
setting unset vs `SAGUARO_IK2`-side `LINK_PICK=driver` and keep the load-time log line in the report. Risk: low -
a slow or noisy timing at load where the two paths tie, with `driver` as the escape hatch.

---

## Table

| PR | Area | Applies to dev | Applies to u84a | Answers | Worth it on our hardware | Verdict |
|---|---|---|---|---|---|---|
| 1335 | GLM slots/snapshot | context only (ablation line) - 12-line insert at `generate.cpp:2058` | same | only in the leaking case | yes - GLM multi-conversation on 4x T4, cancelled reads | **take now** |
| 1371 | hy4 TP races | half (`hy4_tp.cpp` only) | clean, all 10 hunks | unchanged (bugfix) | yes - Hy4 `--tp 4` is live; deadlock + wrong-x16 + pinned leaks | **take with u84a** (Summer half now) |
| 1256 | mm3/ik2 GPU link | clean | clean | unchanged (same bytes) | yes - ik2 `--tp 2` on two T4s is live, no P2P | **take now** |
| 1316 | hy4 attn_combine | clean | clean | claimed same bits | small gain on 40-SM cards; no new cross-device state | **later** (T4 identity + decode check) |
| 1355 | hy4 PP x STREAM_PIPE | no (code absent) | clean | unchanged (lock only while `pp_live`) | not today: both switches opt-in, off in our config | **take with u84a** (insurance) |
| 1243 | DS4 AMD prefill | clean (docs hunk only fails) | clean | **changes** FP8 codes / continuations | yes for the RX 9070 XT, unproven by the author | **take as opt-in** (KL on the 9070 XT first) |
| 1334 | GLM image checkpoints | 3/9 hunks | 3/9 hunks | unchanged (hash mismatch -> full read) | only if we run GLM with pictures; not live today | **later** (hand port after u84a) |
| 1345 | DS4 stopped read | 11/15 hunks (4 are our keepread block) | 11/15 | unchanged for exact resends | overlaps our `SAGUARO_DS4_KEEP_READ` | **skip** - port the yield-at-chunk idea only |
| 1347 | GLM pool demotions | fuzz-only | fuzz-only | unchanged | no - we never ported fixed moves / same-answers | **skip** |
| 1337 | GLM DSA prompt indexer | all but `glm_prefill.cu` (our restructured prefill) | same | claimed identical | none: `>= sm_80` only, never on HIP; we are sm_75/sm_61/gfx1201 | **skip** |
| 1310 | hy4 hc_fin split | clean | clean | claimed same bits | +0.8% on V100; process-wide `static wsum` vs our `--tp 4` | **skip** unless per-device scratch + T4 numbers |
| 1312 | hy4 rmsnorm split | clean | clean | claimed same bits | gain unquantified; same `static wsum` hazard | **skip** (same condition) |
| 1369 | ling `--layer-split` | no (`src/ling` absent) | clean | unchanged default | only with Ling; their own table shows no gain on equal cards | **take with u84b (Ling)** |
| 1370 | ling `--tp` + experts | no | all but `glmd_dec.cu` (we have no glmd) | claimed bit-exact | not now: no Ling profile; sm_75 + mapped-PCIe unproven | **take with u84b (Ling)** |

## Order to take them

1. **#1371** - `hy4_tp.cpp` (the `Summer` deadlock) on dev now, the rest with the u84a merge: a hang and a stale
   FP16 cache on a live `--tp 4` profile outrank everything else here.
2. **#1256** - one header, exact, the live 2x T4 Inkling profile; measure here after landing.
3. **#1335** - 12 lines against a cross-conversation context leak on the live GLM profile, plus the slot-folder
   line in the 1.2.5 notes.
4. **#1316** - once the T4 identity spot check + decode A/B pass (and the HIP syntax check).
5. **#1355** - inside u84a; inert for us, removes a crash we would otherwise inherit if a user turns on both
   switches.
6. **#1243** - after a KL run on the 9070 XT with the quant we run there; land it with the setting pinned off (or
   on only if the KL is at our floor).
7. **#1334** - hand port after u84a lands, if picture-heavy GLM sessions enter the live stack.
8. **#1370 + #1369** - with u84b, only if we decide to ship Ling, and only after the u84a review closes the glmd
   gap.
9. **#1345** (skip the PR; take the yield-at-chunk idea as our own DS4 branch), then **#1347**, **#1337**,
   **#1310**, **#1312** - skipped, with the re-triage conditions recorded above.

## Open questions

1. **The u84a intake cannot build `maya-ling` as committed**: `CMakeLists.txt:1141` links
   `src/kernels/cuda/glmd_{dec,batch}.cu` and `src/ling/ling_model.cu` includes
   `maya/kernels/glmd_{dec,batch}.hpp`, none of which exist in `saguaro/q1-u84a-merge`; the in-review worktree is
   adding them. Which branch closes it, and does u84a (or u84b) also bring a Ling config, docs page and serve
   wiring - or do we keep the engine unbuilt? #1369/#1370 wait on that answer.
2. **Is u84b the v1.1.85 intake?** #1256, #1369 and #1370 are based on `fc4a64c6` (v1.1.85), which is not in our
   objects; their clean applies above are against v1.1.84. Re-run the apply checks when v1.1.85 lands.
3. **#1371 twice?** The `hy4_tp.cpp` half applies on dev and on u84a. Take it once on dev and let the u84a merge
   carry it, or hold it for the intake - which does the review prefer?
4. **#1345's yield-at-chunk**: do we want it as a topic branch under `SAGUARO_DS4_KEEP_READ`? The measurable
   question is whether a STOP that ends at a chunk lets our landing deepen from the last
   `SAGUARO_DS4_KEEP_READ_STEP` (8192) point to the exact stop token without the part-way-state caveats upstream
   needed for `DS4_PROMPT_SKIP`.
5. **#1243's baseline**: which DeepSeek quant and placement do we actually run on the 9070 XT today (MXFP4 experts
   with paired gate/up + down, or IQ2_S), and do we have a stored KL baseline to compare against?
6. **Report #1310/#1312's `static float* wsum` upstream** as the same class of bug #1371 fixes (one pointer for
   every device, `cudaFree`d while other ranks launch) - before we spend a T4 run measuring them?
7. Should `docs/UPSTREAM.md` §7's triage log gain a row for this pass (newest PR checked #1371, fetched
   2026-11-29), and should its report path point here?
