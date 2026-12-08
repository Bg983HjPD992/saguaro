# port-basalt-robustness - audit of the fukc-gihtub robustness series + PR 1727

Source: `REPORT-up-basalt-1207.md` top-10 item 7 (nine commits + PR 1727 fixing #1647).
Task: audit our equivalents, fix what matches. EXACT. This is an audit, not a blind port.

Upstream clone: `scratch/basalt` (main `33a369a3`), PRs fetched as `pr-1727` / `pr-1767`.
Extracted diffs: `scratch/basalt-robustness/*.diff` (11 files).

## Verdicts (all 11 items)

| upstream | bug class | ours | verdict |
|---|---|---|---|
| `7d1caaa9` | CUDA error checkpoints name where a sticky error first surfaces | diagnostics improvement, not a bug class | **N/A** (no match) |
| `c937d9f4` | expert cache `device_slot` rejects slots past the live count | `expert_cache.cpp:669-676` bounds-checks against `slots_` | **N/A** (prevented by design) |
| `1c429127` | plan branch checks `host_res` before it indexes it | plan branch dereferenced `d.host_res` unguarded | **FIXED** |
| `1cb7efe5` | a verify window's early return resets `job_of` too | early returns skipped the `job_of` reset | **FIXED** |
| `e7c8449c` | `set_plan_slot` clears the device plan's kind table | our `GpuPlanSink` has no `ext_kind` field | **N/A** (no match) |
| `69851789` | pipelined driver stops the warm batch on every exit | no `run_pair`/`warm_pool`/`set_cpu_warm`; only one-shot `NextLaunch` | **N/A** (no match) |
| `5ba7ee9f` | prompt loan's layout checked against the mapped extent | invariant holds by construction | **N/A** (prevented by design) |
| `cad64821` | re-taken loan slots skip the table detour | no `split_loan`/`LoanSplit`/`again`; `refill_one` refills the whole old loan first | **N/A** (no match) |
| `c86a6d73` | window dispatch's exit hygiene + missing residency table test | test ported (adapted) | **PORTED** |
| PR 1727 | PLE gather pool's claims are per gather (generation-reset race) | single-I/O-thread ticket design, no generation counters | **N/A** (no match) |
| PR 1767 | async loan return (feature/perf) | our loan structure differs | **N/A** (no match) |

## Fixes applied

### `1cb7efe5` - `job_of` reset on every dispatch exit

`expert_pool_dispatch_multi` (`engines/qfn/src/core/expert_source.cpp`) cleared
`drive.failed` per window on a reused dispatch object (`generate.cpp:16365`), but only
reset the expert->job map (`job_of`) on the normal path. An early return (out-of-range id,
missing blob) left stale `job_of` indices for the next window's entries to reuse.

Fix: a `JobOfReset` RAII guard now resets `job_of` on every exit; the redundant
normal-path reset loop is removed. The cold-overlap between-batch reset is kept.

### `1c429127` - null-guard the plan branch's residency table

The device-planned branch dereferenced `d.host_res` unguarded while the host-planned branch
guards it (`expert_source.cpp:5453-5454`). A missing residency table now reads as "nothing
is resident" in all three plan-branch sites:
- nmiss count (`:5332`): `(d.host_res == nullptr || d.host_res[...] < 0)`
- tail-skip (`:5353`): `if (d.host_res != nullptr && d.host_res[...] >= 0) continue;`
- kind decision (`:5385`): `const int32_t slot = d.host_res != nullptr ? d.host_res[...] : -1;`

The single-token `expert_pool_dispatch` is already guarded by `graph_hits` (`:5121`), so no
change was needed there.

## Test ported (`c86a6d73`)

`engines/qfn/tests/core/expert_dispatch_test.cpp` - the window dispatch's exit hygiene.
Adapted from upstream's CPU-only test to this tree:
- no `expert_layout_none` (the default canonical Q2_0 layout is used);
- buffers sized `2 * H` because this tree's dispatch eagerly activation-quantizes every
  token's row when any CPU expert is present (`expert_source.cpp:5523-5535`).

Two windows: an out-of-range id fails mid-build (`job_of` comes back clean), and a device
plan with no residency table fails at the first job (`job_of` clean, no crash on the null
`host_res`).

Registered in `engines/qfn/CMakeLists.txt` after `expert_cache_slot_guard_test`, inside the
existing `if(SAGUARO_BUILD_TESTS AND SAGUARO_NATIVE_EXPERTS)` block.

## Build / test status

- Configured `engines/qfn` standalone (CPU-only would skip the expert tests; they live under
  the `SAGUARO_ENABLE_CUDA OR SAGUARO_ENABLE_HIP` gate at `CMakeLists.txt:519`, so CUDA was
  enabled even though the test itself is CPU-only at runtime).
- Built `expert_dispatch_test` with CUDA 13.1 (`/usr/local/cuda-13.1`), sm_75. **Build
  succeeded** (146/146, `expert_dispatch_test` linked) - this is the compile-verification.
- **The test cannot run on this host**: the activation-quantize kernel the dispatch calls
  (`act_quant_q8_1`, `src/kernels/cpu/expert.cpp`) is compiled with
  `-mavx512f/bw/vl/dq/vnni/vbmi` and uses `_mm512_*` intrinsics unconditionally
  (`CMakeLists.txt:1845-1846`). This host is an Ivy Bridge Xeon E5-2660 v2 (AVX only, no
  AVX-512), so the test SIGILLs. This is a **host limitation, not a code defect**.

## Card script

`scratch/port-basalt-robustness/run.sh` - builds and runs the dispatch test, reporting the
result per host class. It detects the SIGILL and reports it as a host limitation.

**Host classes that apply:** this is a CPU-side fix in `expert_pool_dispatch_multi`. It
touches no GPU code path, so **none** of the GPU host classes (T4 sm_75, RX 9070 XT
gfx1201, P40 sm_61, Mac Metal) are exercised by it. The only host requirement is a CPU with
AVX-512 (Skylake-SP and newer, Zen 4/5). On any pre-AVX-512 CPU the test SIGILLs (host
limitation); on any AVX-512 CPU it must pass.

## GPU tests left to the manager

None. This change is CPU-only; it touches no GPU code path. The manager should run
`expert_dispatch_test` on an AVX-512 host to confirm it passes.

## Commits

- `1a489ab42` - expert_source: reset job_of on every dispatch exit, guard the plan branch's residency table
- `689166cee` - tests: expert_dispatch_test - window dispatch exit hygiene (port of c86a6d73)