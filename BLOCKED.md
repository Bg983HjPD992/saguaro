# BLOCKED - the plan's required step 2 (card timing on mortar) needs a GPU test, which this run may not use; it is a manager action.

**What is blocked.** PLAN-mortar-2k-read-gap.md step 2 - "time 2K reads 10x per arm, report the per-read fixed cost
(ms) and which item it is" - on the mortar card (RX 9070 XT, gfx1201). The coder deferred it (REPORT §5) and the
review's FIX-FIRST ground is exactly this item, and it is not a ground the coder can fix here.

**Why.** The step requires running the engine and the bench harness against the card. The run instructions forbid GPU
use ("never run anything that uses a GPU (no CUDA/HIP test binaries, no engine, no nvidia-smi load) ... leave GPU
tests to the manager"). No off-card substitute produces the per-read fixed-cost figure: the coder's §2 diff analysis
already rules the request setup out, and pinning the remaining candidates (K/V backing per read, prefill start,
first-window capture, VMM mapping) needs measured timings the card alone can give.

**What was tried.** The coder completed the off-card half (step 1, REPORT §1-§2: path analysis + v1.3.12..HEAD diff
of the GEN 1 per-read setup, all claims re-verified by this review against the code) and the fixed-cost arithmetic
(REPORT §4: +27 ms at 2K, +11 ms at 8K, ~15-25 ms fixed per read). Step 2's exact commands and protocol are written
in REPORT §5. No code changed, so there was nothing else buildable/testable here to stand in for it.

**What would unblock it.** A manager card session on mortar under the plan's protocol (CLAIM in /tmp/gpu-status,
unload :8080 only if loaded, own copy on :8091+, own paths, ONE load): run the G3-form bench or the harness directly
(REPORT §5 gives both command forms), time 2K reads 10x per arm (beta.10 vs v1.3.12), collect the engine's per-read
`read_ms` / `prompt_ms`, and record the fixed cost and its spread; then A/B the §2 candidates if a cost is confirmed.