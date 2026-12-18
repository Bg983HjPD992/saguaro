# QUESTIONS-metal-unify - decisions for Ken (DESIGN-metal-unify.md)

Each question has a recommendation. The section numbers refer to DESIGN-metal-unify.md.

## Q1. What "the same design" means for the model's forward pass (the scope)

**Today.** The Mac already runs QFN's shared program layer: the serve loop, the store, saves, drafting control, PLE
and the plan at load. The model's forward is a separate Metal program, the decode window (window.cpp +
prompt_chain.inc, ~3.1K lines). The ~300 CUDA kernel entry points the shared layer code calls are stubs on Metal
(stubs*.cpp).

**Options.**
- (a) One Model interface with two QFN step implementations, CudaStep (today's layer graphs) and MetalStep (the
  window).
  - Everything above the step is one code path: scheduling, conversations, memory, give-way, pressure, saves,
    sampling, drafting control, serve.
  - The kernels go into one registry.
  - About half of the Metal host code is deleted (~4.5K lines). ~4.8K Metal-only host lines remain, plus the 6.3K
    lines of MSL.
- (b) Metal implements CUDA's ~300 entry points so it runs the same layer code.
  - That is months of kernel work.
  - Speed is unknown: the window's one-command-buffer chain with per-layer expert handshakes is what makes the Mac
    fast.
  - The CUDA layer code is shaped around VRAM slots, staging and the CPU lane, none of which the Mac has.

**Recommendation: (a).** It removes every duplicated policy, which is where the Mac's bugs come from (the arena
regrow is one). The part that stays per backend is the forward pass, the same split CUDA and HIP already have at the
kernel level.

## Q2. The give-way order on unified memory (Mac): idle conversations park to disk before the expert arena shrinks

**The table.** MEM-7's table frees "VRAM of idle conversations, moved to RAM" at ranks 3 and 6, before the expert
VRAM cache at rank 7. On the Mac, VRAM is RAM, so moving frees nothing.

**Today.** The arena gives first, and an idle conversation's K/V is never given back: an idle slot keeps its
high-water cap, 262144 cells in the 1.3.10-rc1 gate's case. That is half of the live bug.

**Proposal.** On a unified pool:
- ranks 3/6 = **park to disk**: save if not already saved, then free;
- rank 5 (the expert RAM tier) is empty;
- the order itself is unchanged.

So a 100K idle conversation goes to the SSD before the arena shrinks, and comes back with a restore of a few seconds
when its owner returns. Within `recent_s` (rank 6) that happens only after rank 3 is exhausted.

**Recommendation: yes.** Amend the wording of MEM-7 and LIFE-10 for unified memory ("to RAM" reads "to disk"; the
order is unchanged). Only Ken may change MEM-7.

The Mac agent measures the park/restore seconds first (DESIGN 8.10). If a 262K park takes more than ~10 s on the
Mac's SSD, revisit rank 6.

## Q3. The arena's size rule in 1.4 shared mode

**Proposal.**
- The arena fills to the engine's own footprint cap and gives way to K/V. This is Ken 12-17's call, as implemented by
  the Mac's reference branch.
- Free bytes are judged against that cap, not against macOS's available-now.
- Other programs are answered only by the pressure path (warn/critical -> give; 10 s normal + the 1.3.4 hysteresis ->
  regrow).
- The stock Qwen4 Mac configs set `SAGUARO_METAL_ARENA_GB` (a fixed 14.4 GB). In 1.4 it becomes a **ceiling** (like
  `vram_cap_mib`), classified in P6's names.csv.

**Recommendation: yes,** with `SAGUARO_METAL_ARENA_GB` as a ceiling. Today's "kept as set even above the cap (your
choice)" stays as an over-allocation flag (Ken 12-16: warn, never refuse).

## Q4. Where the regrow fix ships

You decided 12-18 that it goes into 1.4, not 1.3.12.

**Proposal.** In this design it is the P3 jobs MU-1..MU-5 (21-36 agent-hours + one Mac gate round), so it ships in
**1.4.0** with the rest of the memory fix. The Mac agent's branch `saguaro/q1-mac-arena-fill`:
- is the reference: its scenario and numbers become MU-2's acceptance;
- is not merged as code.

It is not in this repository yet; MU-2 starts by fetching it.

**Recommendation:** as above. Until 1.4.0, the Mac runs v1.3.11 with today's behaviour. Use the reference branch on
the Mac's beta install if you want relief sooner (your call, not part of this plan).

## Q5. CI for the Metal GPU tests

**The problem.** GitHub's hosted macOS runner exposes a virtual GPU without the Apple7 family. macos.yml already
skips GPU tests there ("a virtual Mac's GPU does not"). Hosted CI can build every Metal engine and run every CPU
suite (L0/L1, gpu::fake with a unified device), but not the Metal kernel parity tests.

**Options.**
- (a) Hosted CI = build + CPU suites; GPU parity (`ctest -L gpu-metal`) runs on the Mac in each gate round.
- (b) A self-hosted runner on the Mac, idle-only and low priority.
- (c) A paid Apple-silicon CI service.

**Recommendation: (a).** The Mac is a small-task, low-priority host with no ssh. An always-on runner there fits badly.
Revisit (b) if a second Mac becomes available. The Mac agent first checks whether `macos-14` runners report Apple7
(DESIGN 8.8); if they do, hosted CI runs the parity suite too.

## Q6. GLM on Metal keeps ggml-metal as its kernel source in 1.4

GLM's Metal forward is ggml graphs on ggml-metal (src/metal/glm_metal.cpp), not our MSL. In the P7 GLM port it
becomes models/glm's Metal step behind the shared interface:
- the serve loop, sampler, drafting loop, snapshots and the expert pool's policy are deleted;
- ggml-metal stays the kernel source, its buffers counted in the Ledger as one owner.

Porting GLM to our MSL kernels has no measured benefit yet.

**Recommendation:** keep ggml-metal for 1.4; consider MSL only if a Mac G3 shows a gap.

## Q7. K/V growth on Metal: copy vs chunked parts

**The constraint.** Metal wires every page of a buffer while a command buffer uses it (window.cpp:394-395), so the
window grows K/V by allocating a bigger buffer and copying.

**Options.**
- (a) Keep copy growth, moved onto the `mem` thread ahead of need (the pre-grow) so it never runs inside a step. This
  matches your 12-16 Q11 answer (`copy` binding on Metal in 1.4.0).
- (b) Chunked state parts (e.g. 64 MiB chunks) with a pointer table in the kernels' argument struct: no copy, growth
  = one new buffer in the residency set, and shrink/park frees chunks. The cost is one indirection per K/V read in
  the attention kernels.

**Recommendation:** (a) in 1.4.0 (P3). (b) as the P4/P6 target only if the Mac measures its decode cost at <= 0.5 %
at 8K/32K/128K (D-025's bar; DESIGN 8.1-8.2). Above that, it comes to you with the numbers.

## Q8. One Metal runtime in metal-cpp (C++), retiring the Objective-C++ face

There are two Metal runtimes in one process today:
- strata::gpu on metal-cpp, which the shared code and the Ledger see;
- mtl_rt.mm in Objective-C++, which the window, the parity tests and IK2 use.

**Recommendation:** merge them into one src/gpu/metal on metal-cpp. It is plain C++, setup already downloads it, and
the residency set is already there. One device and one residency set; every buffer goes through the Ledger. The parity
programs and IK2 move onto it (MU-9, P4).

**Alternative:** keep Objective-C++ as the one runtime. That is equally workable, but it would make metal-cpp a
second dependency for nothing.

## Q9. Release notes and the plan

**Recommendation:** in PLAN-migration and ARCH:
- delete P10;
- correct ARCH 17.1 ("QFN on Metal follows P2-P4 automatically" is true for the program layer only, not for memory:
  the Ledger cannot see the window's buffers today);
- add the MU jobs to P3/P4/P6/P7 as DESIGN section 6 lists.

GLM and IK2 Metal release notes (S-22) then say "on the 1.4 runtime from their P7 release" instead of "1.5".
