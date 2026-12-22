# REVIEW-RESULT - gl-speed-tp (the 4 x T4 collectives: TP2 per P2P pair x 2 stages)

VERDICT: MERGE-WITH-NITS

Reviewed `git diff c3c2b0799..HEAD` (3 commits: 2956cbb44 the hand-off, 0e9c99521 the plan's fake-card rows,
03abb0457 the report) against PLAN-gl-speed-tp.md and REPORT-gl-speed-tp.md. Six files: REPORT + five under
models/glimmer (glm_model.cpp +68, kernels/glm_handoff.hpp new +155, kernels/glm_tp_comm.hpp's note, the two
test files +172/+73). No correctness bug found; the feature-OFF paths are byte-identical by construction; every
check the report names re-run green by me first-hand, CPU only. Two nits (both cosmetic) and four info items
below; the plan's conformance table is under it.

## What I re-ran myself (CPU only, one at a time, at HEAD 03abb0457)

- **glm_tp_comm_test** (the module the plan names): 537 checks OK, rc 0 - matches the report
  (scratch/review-test-comm.log).
- **glimmer_layout_test** (the module carrying the plan's bar + layout-key rows): 150 checks, 0 failed, rc 0;
  "wide: tp2 x 2 vs tp4 worst rel 3.09e-07 (bar 1e-05)" - matches the report exactly
  (scratch/review-test-layout.log).
- **HIP syntax check**, the brief's exact command (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, "src/ 110 of 110, engines/qfn 82 of 82 HIP compiles clean for gfx1201" (scratch/review-hip-check.log).
- **CUDA sm_75 compile build**, fresh dir (scratch/review-cu-build): configure rc 0
  (scratch/review-cu-configure.log); the 12 glimmer-scope targets (glimmer_model, glimmer_tp, glimmer_kernels,
  glimmer_head, glimmer_dflash2, glimmer_cpu_slice, glimmer_vision + the five test binaries) 60/60, rc 0
  (scratch/review-cu-build.log). nvcc V13.1.115, -DCMAKE_CUDA_ARCHITECTURES=75 -> the ninja command DB carries
  `--generate-code=arch=compute_75,code=[compute_75,sm_75]` (verified, as the report claims). Compile-only: no
  device touched, no binary run. The warnings in the log are all pre-existing and all in src/ files outside the
  diff (weights.cpp format, exl3.cu unused WmmaSmem, glm_fast.cu, glm_ffn.cu dsigmoid); zero name a file of
  the diff. The report's target list is right - `glimmer_linear` is an INTERFACE lib (CMakeLists.txt:44) and
  not a buildable target (the report's first configure attempt's failure the coder disclosed).
- **CPU build + saguaro-model link**: up to date at HEAD (`cmake --build scratch/build-gltp --target
  saguaro-model` -> "ninja: no work to do"); the test binaries likewise up to date at HEAD.
- **Test diffs purely additive**: glm_tp_comm_test.cpp +172/-0, glm_layout_test.cpp +73/-0 - no assertion
  weakened or removed; the tallies are consistent (comm 478+59=537; layout 143+7=150, both re-run green).
- **Scope of the diff**: serve/qfn_engine.py, engines/ and src/ untouched (the generated file's rule is not
  engaged); no path outside the repo in the diff (the only "/tmp" string is the report's own disclosure text);
  no secrets.
- **Feature OFF unchanged**: B_HAND sizes only when d.handoff (glm_model.cpp:144, set at :618 from
  stages.size() > 1); the walk's hand-off branch runs only when si + 1 < stages.size() (glm_model.cpp:1006);
  build_handoffs() builds nothing on a one-stage placement (glm_model.cpp:669-687); the ScratchView carve
  fires on one card only (glm_model.cpp:1093-1095), where B_HAND is 0 B; the Buf enum addition is internal
  (the enum is the only index; carve_bytes adds align_up(0) = 0 with the hand-off off). The one-card / TP4 /
  layer-split-off paths take byte-identical code.

## Findings

No correctness bugs, no lock or thread hazard (GlmHandoff carries no lock and the walk drives it from the one
host thread; no nested acquire anywhere in the diff), no stdout interleaving (the diff adds no print outside
the tests), no generated-file or engines/ touch, no weakened test. By severity:

**NIT-1 - per_slot_bytes no longer matches what grow() sizes (glm_spec.hpp:148-171, :460).** The comment
(:149-150) claims "exactly the buffers glm_model.cpp's Impl::grow() sizes per slot", but B_HAND (2 x E floats
per slot, multi-stage placements only - glm_model.cpp:116, :144) is not in the estimate, so
describe_placed's descriptive `work_bytes` (glm_spec.hpp:460) undercounts a multi-stage placement's workspace
by 2 x E x 4 B per slot. No correctness impact: the placed spec.scratch is overridden with the exact
carve_bytes over the placed Dims - B_HAND included (glm_model.cpp:765-776) - and the ScratchView carve path
is one-card-only (glm_model.cpp:1093-1095), where the hand-off buffer is 0 B. Worth a comment fix or the
2 x E added to the estimate; not blocking.

**NIT-2 - the report's warning tally undercounts (REPORT-gl-speed-tp.md:141-143).** "The two warnings in the
log are pre-existing" - my fresh CUDA build shows pre-existing warnings in four src/ files (weights.cpp,
exl3.cu, glm_fast.cu, glm_ffn.cu), not two sites. All outside the diff; the substantive claim (no warning
names a file of the diff) holds. Report wording only.

**INFO-1 - the hand-off kind is picked for one pair but applied per pair (glm_place.hpp:388-392 vs
glm_model.cpp:669-687).** row_plan sets st.handoff from (devs.back(), next-stage devs.front()) via
handoff_comm, while build_handoffs() builds from members.front() to every next-stage member. GlmHandoff's
per-pair fallback keeps every topology correct (glm_handoff.hpp:64-71: a Peer kind without P2P rides the
bounce; None / Nvlink take the device layer's pick). On mangonel's 2+2 both members of a stage sit on one
socket, so all hand-off pairs are uniform (the bounce). A hypothetical topology where front() has P2P and
back() does not would request the bounce for pairs where a peer copy would work - a performance nuance, never
a correctness one. No action; noted so the manager knows the shape.

**INFO-2 - the source's sync_dev removal rests on null-stream ordering (glm_model.cpp:1006-1035, was the
old :970-981).** Verified sound for the tree as it stands: the family's kernels launch on the stream passed
in (the walk passes nullptr; the glm_ffn.cu:30 shape), gm::d2d is a blocking cudaMemcpy (glm_mem.cu:42-44),
the CPU backend is plain synchronous copies (glm_mem_cpu.cpp:31-33, :50-53), and the group's all_reduce
completes with a stream sync before the stage's last kernels run. The coder disclosed exactly this (report
open Q3, card item 5): with per-card streams (technique 1 / P9's wiring) the push orders on the source's
stream and complete becomes the event wait - both headers name that as the engine's job. Correct today; the
card run is where streams show it.

**INFO-3 - a refused push mid-bounce leaves issued copies on the stream (glm_handoff.hpp:96-115).** push()
returns false with pending_ unset after some chunks may have been issued; the walk throws
(glm_model.cpp:1022-1024) and the destructor unpins the ring. Error path only (a copy refusal), and the same
shape exec's HostBounceComm::move carries (comm_impl.hpp:250-265). No action.

**INFO-4 - where the plan's bar clause lands.** The plan reads "fake-card tests (glm_tp_comm_test runs on
fake cards): TP2x2 logits = TP4 logits within the documented bar". The model-level logits comparison lives in
glimmer_layout_test (fake cards via maya_gpu_fake - the direct TP2 x 2-vs-TP4 wide-pack comparison at
glm_layout_test.cpp:346-360, 3.09e-07 against the 1e-5 bar, re-run green by me), while the plan-named
glm_tp_comm_test - a Comm-level test with no model - carries the hand-off's unit section and the two
layouts' per-step booking (glm_tp_comm_test.cpp:452-615, 537 checks, re-run green). A comm test cannot express
a logits comparison; both modules are fake-card and the report discloses the placement. Noted for the
manager, not a gap.

## Plan conformance

The plan is one paragraph; its clauses are the rows. Every row done, each with its commit.

| plan clause | state |
|---|---|
| Make the 4-card layout TP2 within each pair x 2 pipeline stages, so a token crosses the socket once | done (2956cbb44 - GlmHandoff + the walk's fused one-transfer-per-destination hand-off; the tp_stages row was in the tree - mangonel-tp2x2 the default row, glm_place.hpp:240, and exec::choose's socket-pairs answer; under TP2 x 2 the hand-off is the layout's only cross-socket traffic - the collectives stay inside the pairs, booked in glm_tp_comm_test) |
| Keep TP4 selectable (layout key in the plan) | done (0e9c99521 - the config's "layout" key: serve/model_host.py:59-60 -> --layout -> ModelConfig.layout -> place_config, glm_spec.hpp:377-408; the mangonel-tp4 row (glm_place.hpp:242) places one stage of four whose all-reduce crosses the sockets; booked in glimmer_layout_test's place_config section on mangonel's 2+2 facts, re-run green by me) |
| Async pushes for the stage hand-off | done (2956cbb44 - GlmHandoff's push/complete phases, glm_handoff.hpp:92-127; the walk pushes every destination's transfer then completes every one, glm_model.cpp:1020-1034, one host thread driving; the overlap the real per-card streams give is disclosed as awaiting technique 1 / P9's wiring - report open Q3, card item 5) |
| Fuse each layer's partial sums into one transfer | done (2956cbb44 - the stage's whole payload (the residual and the normed input carrying the accumulated sums) staged contiguous on the source and pushed in ONE transfer per destination, where it was two, glm_model.cpp:1017-1033; 0e9c99521 - each layer's TP2 x 2 collectives booked as one within-pair transfer per member per sum point, 2 a layer; the plan's own reference ranks the all-reduce protocol's small-message shape (technique 7 (iii)) "only if (i)+(ii) measure short on the box", ref/UPSTREAM-glimmer.md:382-384 - that protocol reading stays the manager's call after the A/B, surfaced as the report's open Q1) |
| Do not touch glimmer_linear's GEMV kernels (gl-speed-mmvq does) | done (the diff is six files - the REPORT + five under models/glimmer (glm_model.cpp, glm_handoff.hpp new, glm_tp_comm.hpp's note, the two test files); no glimmer_linear source touched) |
| Fake-card tests: TP2 x 2 logits = TP4 logits within the documented bar | done (0e9c99521 - glimmer_layout_test compares the two 4-card layouts directly on the wide pack: worst rel 3.09e-07 against the family's 1e-5 bar, re-run by me green; the plan-named glm_tp_comm_test carries the hand-off's unit + the layouts' booking, 537 checks, re-run by me green - see INFO-4 for the clause's landing) |
| The plan books both layouts right | done (0e9c99521 - the two layouts' per-step transfer shapes on mangonel's 2+2 facts booked in glm_tp_comm_test (TP4: 4 within-pair peer copies + 64 bounce legs a sum, no peer copy crossing a socket; TP2 x 2: 2 peer copies a collective, no bounce; the hand-off: one fused transfer per destination, peer and bounce) + the layout-key placements booked in glimmer_layout_test; glm_place_test's 48 checks unchanged by the diff) |
| Checks as usual | done (HIP syntax check rc 0 - re-run by me with the brief's exact command; CUDA sm_75 compile build 60/60 rc 0 - re-run by me in a fresh dir, flags verified; CPU build + saguaro-model link up to date at HEAD; the named tests + the two regression modules (glimmer_model_test 114/0, glimmer_kv_tier_test 174/0) green per the report's logs, the changed walk exercised on fake cards by the layout test's read/decode/two-row steps) |
| REPORT with the card A/B to run | done (REPORT-gl-speed-tp.md committed at 03abb0457; the card A/B's five items listed for the manager, none run here) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md - and ref/SPEC-saguaro.md - absent from this
worktree, verified; the diff touches no SPEC rule's behaviour).

## GPU / card work left to the manager (listed, none run here)

The report's card A/B items 1-5: (1) mangonel TP4-vs-TP2 x 2 under G3 (tools/maya_bench.py --compare under
tools/gate/run.py --gate G3, the g3_tp4_q4k / g3_tp2x2_q4k rows); (2) the on-card parity run of
glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on real cards; (3) glm_tp.cu's group sum
against the CPU twin's bits + the ik2 timing; (4) the hand-off's bounce-vs-peer timing on the box; (5) the
hand-off under per-card streams after technique 1 / P9. The CUDA build here is compile-only - no card binary
was run, no engine started, no nvidia-smi.

## Run-rule disclosure

Review only: REVIEW-RESULT.md the only file written and committed (named-path add past the shared exclude);
no code edited, nothing else committed; no BLOCKED.md (nothing blocked, no FIX-FIRST ground); no sub-agents;
relative paths for every command (the HIP check's two toolchain arguments are the brief's own, used exactly
as given); scratch/ for every log and the fresh CUDA build dir; the test modules run one at a time - the
plan-named glm_tp_comm_test plus glimmer_layout_test, the module carrying the plan's bar + layout-key rows;
no GPU work (the builds compile GPU code only, no device touched); no cd, no git stash, no pkill -f /
pgrep -f; no Co-Authored-By / Claude-Session / Assisted-by lines; nothing pushed (the manager pushes).
tools/review_lint.py REVIEW-RESULT.md: OK.