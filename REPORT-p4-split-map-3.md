# REPORT-p4-split-map-3.md - P4 item 1's third map pass: what is left in QFN main() after p4 units 1-13

Base: rel-140b9 (1.4.0-beta.9, ba4dc3f9b - this worktree's HEAD), branch saguaro/q1-p4-split-map-3. Units 8, 10, 11
and 12 are merged in HEAD (the int-14h merges dbf72797a / 1a204b52f / 7f23fb757 / 418566fa5). Units 9 and 13 are the
reviewed branches saguaro/q1-p4-unit-9 (tip 67d6ad059) and saguaro/q1-p4-unit-13 (tip c49076de7) - their diffs were
read as if merged, per the plan, and the map marks R08/R20/R21-obs and R30 accordingly. The next integration branch
saguaro/q1-int-14i already carries unit 9's merge (3889e3cf4) plus mu-2-mac-drain, nc-n0-9, slot-alone-speed-14,
p3-qe-refusals-reland and crash-paths-audit. Same method and sections as ref/REPORT-p4-split-map-2.md: the region map
of engines/qfn/src/program/generate.cpp as it stands, the collision landscape at every active branch's current tip,
the next six units ranked lowest-collision first with the expected conflicts between them, and the count of what is
left of main(). Map only - no code moves, no files changed but this report (plus scratch/ artifacts).

## 1. What changed since the second map

- generate.cpp: 31,271 -> 32,311 lines (+1,040 net). The 618d88c56b..HEAD diff is 221 hunks: units 8/10/11/12's
  moves and call-site rewrites, plus the int-14g/int-14h/beta.8/beta.9 work that grew the file (the grow-path,
  read-share, conv-identity, MU/Mac and crash-path landings; the largest single insertions sit inside R26 (+198 at
  the fatal-trace block), R27 (+278), R32 (+227) and R56 (+189)).
- Units 8-13 (paths verified): R18+R19 -> `strata/platform/host_telemetry` (unit 8, df6248e79f, in HEAD); R22 ->
  `strata/conv/checkpoint.hpp` (unit 10, 73cf6b502, in HEAD, header-only with the 12 using-declarations re-export);
  R24 -> `strata/model/control_vectors` (unit 11, in HEAD); R35 -> `strata/mem/chunk_plan` (unit 12, d55d9edda, in
  HEAD, the 21-member ChunkPlanState); R08 + R21's obs half + R20's two globals -> `strata/obs` (unit 9, a98d8f161,
  +44/-200 in generate.cpp, in review - and already merged in int-14i); R30's 628-line split search ->
  `strata/exec/split_search.{hpp,cpp}` (unit 13, +53/-638, in review). Units 9 and 13 are each eight reviews deep;
  both sit FIX-FIRST on one ground only - the plan-named HIP syntax check, unrunnable in this worktree (no ROCm, no
  nvcc on PATH), owed to the manager.
- The map-2 active set is gone. Of its 32 branches, every one except q1-p3-delete-engine-refusals (1 unmerged commit
  left, CONFLICT - re-landed as p3-qe-refusals-reland inside int-14i) and q1-qwen4-ep-build (still active, CLEAN)
  has no unmerged direct generate.cpp commits: int-14e, rocm-pressure-swap, root-ckpt-batch, prefill-pipe-explore/
  stale, port-spec-pipe, p5-ranks, layer-pause-reuse-zero and the whole p3-grow-path / p3-delete-solo-session /
  p3-foreign-pressure / p3-vision-loan-engine / p3-line-protocol set are merged (each re-verified with
  `git merge-base --is-ancestor`). The P3 gates that held map-2's Wave-4 deferrals (M15-M19) are therefore lifted -
  but new work has moved into those zones since (takeover-dead-code, paul-oom-followups, host-guarantee-l1-l2,
  mu-2-mac-drain), so the give-way/pressure zones are collision-light, not clean (section 5).
- New since map-2: int-14i (the next integrator), q1-takeover-dead-code (deletes the inert SAGUARO_SLOT_TAKEOVER
  machinery - R64:129, R65:81, R54:54, R78:47, R52:35), q1-host-guarantee-l1-l2 (R53:16), q1-paul-oom-followups
  (R75:10, R53:8), q1-planner-metal-lines (R32:15), q1-mu-1-metal-ledger (R07:7), q1-qwen4-ep-build + q1-card-ep
  (the stacked pair: R33:11, R14/R15:8 each), and the 1.3.x/Metal residue (section 5's CONFLICT table).
- generate.cpp at this base: `int main` @2916; the serve loop's `for (;;) {` @25892; the file ends at 32311
  (teardown, R84). As if units 9+13 are merged: 31,570 lines, main() 2760-31570 (28,811 lines).

## 2. Files

- `REPORT-p4-split-map-3.md` - this report. Force-added: the shared info/exclude names this exact file
  (`.git/info/exclude:1971`, confirmed with `git check-ignore -v`); the house pattern for reports.
- No source file changed. scratch/ artifacts (all under scratch/, per the constraint):
  - `scratch/p4map3/P4-SPLIT-MAP.md` - the first map, via `git show saguaro/q1-p4-split-map:docs/dev/P4-SPLIT-MAP.md`
    (docs/dev/ does not exist in this worktree; the map lives only on that unmerged branch).
  - `scratch/p4map3/remap.py` + `mapped.tsv` - the re-anchoring (section 3's method); `density.py` + `density.tsv` -
    the per-region dev/env counts at HEAD; `region_table.md` - the section-4 table's raw output.
  - `scratch/p4map3/scan_branches.sh` + `unmerged_gen.txt` - the branch scan (58 refs).
  - `scratch/p4map3/simulate.py` + `sim_out.txt` + `sim_results.txt` + `region_collisions.tsv` + `branch_table.md` -
    the 45 merge simulations and the section-5 tables.
  - `scratch/p4map3/base_to_head.diff` - the 618d88c56b..HEAD diff (the shift model's input).
  - `scratch/p4map3/check.txt` + `regionmap_current.json` - `tools/gen_region_map.py --check` / `--json` output.
  - `scratch/p4map3/cmake_configure.log` + `cpu_build.log` - the CPU build's logs (build dir scratch/build-cpu).

## 3. The shape of generate.cpp at this base

32,311 lines. `int main` @2916; the serve loop's `for (;;) {` @25892; the file ends at 32311. As if units 9+13 are
merged (unit 9: -156 net, all before main; unit 13: -585 net, inside main): 31,570 lines, main() 2760-31570.

Re-anchoring method. Map-2's piecewise shift model no longer fits (221 hunks, +1,040 lines). Instead every map-2
region boundary (618d88c56b coords) was mapped through the base->HEAD diff exactly: each hunk body's context lines
give an old->new line pair (1,615 context lines); a boundary on a context line maps exactly, one on a changed line
pins to the next context line's new position. Verification: the tool's 91 anchor positions all fall inside their
mapped ranges (spot-checked 60+; R85 Options 673->705 and the tool's def@705 agree exactly; int main 3167->2916,
serve loop 24454->25892, file end 31271->32311 all exact). Region ranges are the map's cuts carried through the
mapping; a few boundaries are approximate where the file grew inside a region (R26 +198, R27 +278, R32 +227,
R56 +189, R57 +234 - all real growth, not mapping error). The R41/R42 cut is approximate: disk_checks_of's admit
lambda runs to 13394, spill_from (R42's anchor) starts at 13395; the table carries map-2's cut (13377).

Tool re-anchor. `tools/gen_region_map.py --check`: rc=0, every anchor resolves, the 10 MOVED regions (R04/R11/R12/
R18/R19/R22/R24/R31/R35/R63) resolve at their new homes. R08/R20/R21/R30 still resolve in generate.cpp - units 9/13
are not merged in HEAD; the map marks them "in review".

Counts: 91 first-map regions; 8 fully moved in HEAD (R04/R11/R12/R18/R19/R22/R24/R35); 4 more move with units 9/13
as-if (R08 except SwapHome, R20, R21's obs half, R30); 4 partial remainders in the file (R31 7006-7152, R38
11959-12240, R61 20221-20302, R63 20768-20815); 83 regions have lines; 39 of those are collision-free across all
45 active tips (section 5's zero cells).

## 4. The region map

Columns: `cur` = the range at HEAD (map-2's cut through the section-3 mapping; "-" = fully moved, the remainder
range shown for the five moved-with-seat regions). `dev` = lines matching `cuda|CUDA|Cuda|\.dev\b|[Dd]evice` (the
house grep). `env` = lines containing `getenv`. `unit`/`contents` carried from the first map (units 8-13 changed only
the moved rows; R67/R68/R71/R72's contents grew since - conv_place/read_share/slot_writers/br_gate landed).
`status` = MOVED (unit), in review (unit 9/13 branch), partial (units 3-7), or "-". `collisions` = the union of the
45 active tips' old-side hunks in HEAD coordinates (section 5); "-" = zero across all.

| Reg | cur | lines | dev | env | unit | contents | status | collisions (worst:lines) |
|---|---|---|---|---|---|---|---|---|
| R01 | 1-285 | 285 | 9 | 0 | platform/ (dissolves) | includes + `strata::metal_engine` fwd decls | - | 7 br: q1-int-14i:8,q1-mu-2-mac-drain:6,q1-qwen4-ep-build:2,q1-hip-batch-fault-grow:2 |
| R02 | 286-299 | 14 | 1 | 0 | gpu/ | `under_wddm` - the WDDM pin cap (static `dxg`) | - | - |
| R03 | 300-312 | 13 | 3 | 0 | mem/ | `vram_free_note` (`cudaMemGetInfo`) | - | 1 br: q1-planner-metal-lines:2 |
| R05 | 313-481 | 169 | 2 | 15 | config/ | the env-switch readers: `elastic_slots_mode/give/idle`, `mtp_reserve_plan_env`, `pipe_byield_nodrain_env`, `ckpt_pool_env`, `slot_grid_buckets_env`, ... (read-once statics) | - | 2 br: q1-qwen4-ep-build:2,q1-card-ep:2 |
| R06 | 479-546 | 68 | 14 | 2 | mem/ | `pin_blobs_on`, `adapt_copy_h2d`, `pin_blobs`, `unpin_blobs` | - | 1 br: q1-mu-1-metal-ledger:4 |
| R07 | 547-593 | 47 | 0 | 2 | gpu/ (Metal) | `metal_vram_parts` | - | 2 br: q1-int-14i:10,q1-mu-1-metal-ledger:7 |
| R08 | 594-704 | 111 | 12 | 3 | obs/ + exec/ | `BatchStallWatch`/`BatchStallPhase` (stall scopes) + `SwapHome` (cudaStream_t member - stays) | in review (unit-9 branch): BatchStallWatch/BatchStallPhase + the stall readers move to obs/; SwapHome stays | 1 br: q1-int-14i:37 |
| R09 | 1153-1203 | 51 | 0 | 0 | config/ | `apply_repeatable` + its doc block | - | - |
| R10 | 1204-1557 | 354 | 18 | 0 | app/ | `usage` | - | 1 br: q1-f4-picture-identity:2 |
| R13 | 1558-1577 | 20 | 0 | 0 | config/ | `parse_i64_list` | - | - |
| R14 | 1578-1747 | 170 | 0 | 0 | exec/ | `StageServe` fwd + the Drive comment, `Drive`, `SplitDrive` | - | 2 br: q1-qwen4-ep-build:8,q1-card-ep:8 |
| R15 | 1592-1739 | 148 | 0 | 0 | exec/ | `drive_pool`, `drive_pool_multi`, `drive_fold`, `drive_sync`, `drive_pool_stage`, `drive_pool_split` | - | 2 br: q1-qwen4-ep-build:8,q1-card-ep:8 |
| R16 | 1748-1894 | 147 | 2 | 0 | exec/ | `StageServe` (the CPU-lane serve thread) + `StagePools` | - | - |
| R17 | 1895-1918 | 24 | 7 | 0 | model/+experts/+exec (split) | `GpuStage` (the four-unit struct; the map's Q1 split decision) | - | - |
| R18 | 1919-1920 | 2 | 0 | 0 | platform/ | ram_note/MemSample/mem_sample moved | MOVED unit-8 -> platform/host_telemetry (remainder: the 2-line seat comment) | 1 br: q1-int-14i:1 |
| R19 | 1920-1921 | 2 | 0 | 0 | platform/ | file_tier_activity/drive_read_gbps/stage_text/on_rotational_disk/disk_wait_threads/launch_blocking moved | MOVED unit-8 -> platform/host_telemetry (remainder: the 2-line seat comment) | 1 br: q1-int-14i:2 |
| R20 | 1922-1984 | 63 | 0 | 0 | mem/ | `g_req_vram_free_mib` + `kVramSafeMib` (move with unit 9 - obs/) | in review (unit-9 branch): both globals move to obs/ (extern decl + cpp def) | 1 br: q1-int-14i:62 |
| R21 | 1927-2122 | 196 | 20 | 5 | obs/ + experts/ | `stall_report` + `adapt_nowait/lag/overlap/evict_sync` (move with unit 9); `mem_mark`/`res_check`/`res_patch_pairs`/`res_pairs_alloc` stay (device) | in review (unit-9 branch): stall_report + adapt_* move to obs/; mem_mark/res_* stay (device) | 1 br: q1-int-14i:103 |
| R22 | 2122-2127 | 6 | 1 | 0 | conv/ | JobThread/ConvStreams/ConvSyncScope/ConvCheckpoint/CheckpointPool moved | MOVED unit-10 -> conv/checkpoint.hpp (remainder: the pointer comment + using-declarations re-export) | - |
| R23 | 2128-2451 | 324 | 28 | 4 | exec/ | `StageThreads` (stage worker threads) | - | - |
| R24 | 2201-2202 | 2 | 0 | 0 | model/ | load_control_vectors moved | MOVED unit-11 -> model/control_vectors (remainder: the 2-line seat comment) | - |
| R25 | 2203-2507 | 305 | 29 | 4 | platform/ + exec/ | `pcie_auto_split_ok`, `pcie_fast_link_enabled`, `g_last_h2d_gbps`, `probe_pcie_h2d_gbps`, `pcie_frac_for_gbps`, `measure_pool_affinity`, `PcieAuto` | - | - |
| R26 | 2508-2915 | 408 | 70 | 5 | gpu/ + platform/ + obs/ | `ple_direct_rows_per_s`, `prime_hw_queues`, `batch_graph_layouts`, `wide_window_cap`, `vram_short`, `device_poisoned`, `arena_malloc_wait`, the ring/fatal traces | - | 1 br: q1-planner-metal-lines:7 |
| R27 | 2916-3768 | 853 | 27 | 9 | app/ + serve/ + gpu/ | main start: log-async, build stamp, kernel preload, `--gpu`, stdout fd swap | - | 1 br: q1-f4-picture-identity:2 |
| R28 | 3768-5586 | 1819 | 139 | 35 | config/ + exec/ | flag resolution: layer split, primary device, prefill, `pcie_balance`, `add_foreign`, `card0`, `why_text` | - | 2 br: q1-qwen4-ep-build:7,q1-card-ep:7 |
| R29 | 5586-6065 | 480 | 56 | 9 | model/ | `take` (the PLE hash constants), `load_stage_weights`, stage carving begins | - | 2 br: q1-qwen4-ep-build:2,q1-card-ep:2 |
| R30 | 6066-6693 | 628 | 21 | 10 | exec/ | the split search: 25 lambdas (`gdn_snapshot_bytes`...`stage_of`), PartStat, kAutoLendPct - region-local | in review (unit-13 branch): the whole search moves to exec/split_search.{hpp,cpp} | - |
| R31 | 7006-7152 | 147 | 3 | 2 | sched/ + conv/ | remainder: `slot_drop`, `bslot_ss`, the carve loop, the env IIFEs (`batch_groups_for`/`slots_in_windows` moved by units 3-4) | partial: units 3-4 moved batch_groups_for/slots_in_windows/resolve_groups_auto | - |
| R32 | 7153-8017 | 865 | 70 | 10 | conv/ + spec/ + mem/ + sched/ | the slot-budget / give-order / solo-mode / MTP / fast-lane resolution, `fast_lane_max`, `mtp_pass_idle`, `solo_host_fit`, `back_whole` | - | 1 br: q1-planner-metal-lines:15 |
| R33 | 8899-9999 | 1101 | 97 | 16 | experts/ | `xcache`, `shrink_to`, `cache_bytes`, `read_batch`, `fill_sized`, `fill_stage`, `helper_holds` | - | 2 br: q1-qwen4-ep-build:11,q1-card-ep:11 |
| R34 | 10144-10814 | 671 | 38 | 2 | sample/ + model/ + experts/ + obs/ | the graphs' capture re-capture, `graphs_stale`, `run_head`, `put_input`, `res_put`, `host_res`, the per-token accumulators, the pinned share | - | - |
| R35 | 10815-10867 | 53 | 0 | 1 | mem/ | slots_from_bytes...add moved | MOVED unit-12 -> mem/chunk_plan (remainder: the 21-member ChunkPlanState construction + injected readers + call sites) | - |
| R36 | 10868-11106 | 239 | 20 | 2 | mem/ + conv/ | `kvg_start`, `kvg_ensure`, `heat`, `freeable`, `kvg_trim` (the elastic K/V) | - | 1 br: q1-port-hip-kv-graphs:2 |
| R37 | 11107-11965 | 859 | 40 | 21 | experts/ | `adapt_async_off`, `decide_split_ring`, `share_default_ok`, `cache_slots_for`, `fits_one/fits`, `ring_room`, `old_pick`, `scan`, `probe` | - | - |
| R38 | 11959-12240 | 282 | 32 | 8 | sched/ | remainder: `init_prompt_paths`, `own_fits` (`prompt_pool_of` moved by unit 5) | partial: unit 5 moved prompt_pool_of | - |
| R39 | 12241-12744 | 504 | 93 | 2 | model/ + turbo/ + exec/ | `ram_upload`, `fold_skip_usage`, `turbo_take`, `stage_ver`, `pcie_num_of`, `stage_dev`, `p2p_ok`, `p2p_handoff` | - | 2 br: q1-qwen4-ep-build:2,q1-card-ep:2 |
| R40 | 12745-13162 | 418 | 37 | 3 | spec/ + sched/ | `free_slot_mtp_rows`, `pl_prepare`, `pl_drain`, `adopt_msg_tail`, `drop`, `env_num` | - | 2 br: q1-mac-arena-pressure:3,q1-int-14i:1 |
| R41 | 13163-13377 | 215 | 2 | 1 | conv/ + spec/ | `session_identity`, `CkptUsage`/`ckpt_use`, `ParkFrom`/`park_ss`/`park_draft`, `disk_checks_of`, `state_of` | - | - |
| R42 | 13378-14163 | 786 | 18 | 6 | conv/ + sched/ + spec/ | `admit`, `spill_from`, `state_keep`, `state_key/run_print/print/note/check`, `turn_capture`, `keep_of`, `spill_current`, `park_body`, `spill`, `draft_of`, the RAM-gate admission pass | - | 2 br: q1-int-14i:3,q1-turn-save-commit-miss:2 |
| R43 | 14164-14322 | 159 | 1 | 0 | conv/ + serve/ + obs/ | `live_from_checks`, `park_current`, the `pp_*` timers, `rhb_print`/`rhb_solo`/`rhb_solo_piece` | - | - |
| R44 | 14321-14593 | 273 | 11 | 2 | conv/ + gpu/ | `nonfinite_hit`, `imgs_below`, `gpu_sync_ok`, `main_writers`, `checkpoint_at` with its save/evict body | - | - |
| R45 | 14594-15154 | 561 | 54 | 13 | spec/ + mem/ + experts/ | the `SAGUARO_SPLIT_MTP_BATCH` preamble, `prompt_draft_kv`, `env_i`, `pcie_auto_step`, `num_of`, `res_upload`, `lazy_land`, `apply_pending`, `res_sync` | - | 1 br: q1-int-14i:6 |
| R46 | 15155-15745 | 591 | 44 | 2 | experts/ | `adapt`, `home_of`, the `a_*` state machine, `adapt_tick`, `adapt_quiesce`, `save_profile` | - | - |
| R47 | 15746-16017 | 272 | 9 | 2 | serve/ | `StdinShared`, the stdin reader thread + `getline_fd`, `next_line`, `tr` | - | - |
| R48 | 16018-16329 | 312 | 23 | 4 | serve/ + mem/ + spec/ + sample/ | `env_on`, `vram_line`, `mtp_on`, `slot_state`, `sample` | - | 1 br: q1-int-14i:1 |
| R49 | 16330-16547 | 218 | 16 | 5 | mem/ (vision loan) | `vl_mapped`, `vl_mtp_on`, `vl_slotf`, `vl_add`, `vl_split`, `relend`, `fits` | - | - |
| R50 | 16547-16802 | 256 | 7 | 0 | serve/ + turbo/ + sched/ | `vram_command`, `slot_turbo`, `adm_first` | - | - |
| R51 | 16668-16764 | 97 | 0 | 0 | conv/ + sched/ (split) | `BSlot` (the two-unit struct; the map's 4.1 split), `bs`, `slot_skip_live` | - | - |
| R52 | 16803-17089 | 287 | 3 | 4 | obs/ + sched/ + serve/ | `bdone_stats`, `bdone_say`, `batch_stat_line`, `report_batch_window`, `plan_slot/plan_round/learn_round`, `try_next_line` | - | 2 br: q1-takeover-dead-code:35,q1-paul-oom-followups:4 |
| R53 | 17090-17549 | 460 | 33 | 1 | mem/ + obs/ + conv/ | `direct_slot_copy`, `sync_all`, `failed`, `eslot_dev`, `slot_mem_note`, `kmem_note`, `budget_keep` | - | 4 br: q1-host-guarantee-l1-l2:16,q1-takeover-dead-code:14,q1-paul-oom-followups:8,q1-int-14i:1 |
| R54 | 17550-17782 | 233 | 23 | 0 | mem/ (Broker/give-way) | `give_top`, `give_upload`, `give_body`, `freeable`, `heat`, `give`, `fresh_room`, `rest_candidate/rest_one`, `slot_wake`, `give_parallel`, `take_back` | - | 1 br: q1-takeover-dead-code:54 |
| R55 | 17783-17992 | 210 | 13 | 1 | experts/ + sched/ | the `SAGUARO_XCACHE_VERIFY` preamble, `xcache_verify`, `slot_fit`, `fits`, `slots_low_water`, `free_to_driver` | - | 2 br: q1-hip-batch-fault-grow:3,q1-int-14i:1 |
| R56 | 17993-18691 | 699 | 46 | 2 | mem/ + conv/ | `env_mib` + the VRAM-floor constants, `vlen_consume`, `floor_of`, `vram_floor`, `giveway_step`, `vlen_tick`, `kv_window_step`, `slot_follow_cells`, `slot_residency_restart`, `elastic_idle`, `give_tail` | - | 2 br: q1-int-14i:7,q1-mu-2-mac-drain:5 |
| R57 | 18914-19317 | 404 | 16 | 0 | sched/ | `slot_admit_fit`, `slot_end`, `slot_grow_or_end` | - | 3 br: q1-takeover-dead-code:3,q1-int-14i:2,q1-hip-batch-fault-grow:2 |
| R58 | 19317-19422 | 106 | 14 | 0 | conv/ | `copy_to_slot`, `copy_from_slot`, `copy_slot_into` | - | 1 br: q1-int-14i:1 |
| R59 | 19423-19557 | 135 | 2 | 1 | conv/ + model/ | `yarn_fit`, `yarn_move`, `scale`, `slot_yarn` (the YaRN K/V rows) | - | - |
| R60 | 19558-20220 | 663 | 13 | 3 | sample/ + experts/ + spec/ | `stage_verifier`, `gm`, `adapt_land`, `fl_dump_first`, `fl_verdict`, `pm_verdict`, `pm_collect` | - | 2 br: q1-qwen4-ep-build:4,q1-card-ep:4 |
| R61 | 20221-20302 | 82 | 0 | 0 | sched/ | remainder: `landed`, `group_active`, `end_slots_vram` (`regroup` moved by unit 6) | partial: unit 6 moved stage_quiet/regroup | - |
| R62 | 20303-20764 | 462 | 15 | 0 | sched/ | `pump`, `lane_in`, `pipe_drain` | - | 1 br: q1-int-14i:1 |
| R63 | 20768-20815 | 48 | 11 | 0 | sched/ | remainder: `add_main_streams` (`decode_turn` moved by unit 7) | partial: unit 7 moved decode_turn | - |
| R64 | 20816-21022 | 207 | 21 | 0 | conv/ | `persist_slot`, `takeover_save/restore/land/tick` | - | 2 br: q1-takeover-dead-code:129,q1-int-14i:1 |
| R65 | 21023-21351 | 329 | 11 | 4 | experts/ + exec/ | `launch`, `refill_issue/wait/one/refill/refill_lazy` | - | 4 br: q1-takeover-dead-code:81,q1-qwen4-ep-build:1,q1-int-14i:1,q1-card-ep:1 |
| R66 | 21352-21653 | 302 | 9 | 7 | mem/ (loans) | `lend_want`, `stage_covers`, `lend` | - | 1 br: q1-int-14i:1 |
| R67 | 21654-21972 | 319 | 0 | 0 | serve/ + sched/ | `cy_yield_line`, `AdmReq`, `adm_parse`, `img_decoding`, `conv_place` (the conv-identity placement), `adm_decide`, `adm_take`, `adm_bstop`, `adm_lines`, `read_share_set`, `ShareScope`, `read_share_now`, `adm_lend_covers`, `lent_reaches` | - | - |
| R68 | 21973-22005 | 33 | 2 | 1 | model/ + sched/ | `stage_prefill`, `stage_ss`, `stage_stream` (cudaStream_t), `slot_writers`, `stage_writers` (ConvStreams), `adm_thread_cpus`, `adm_chunk_cap` | - | - |
| R69 | 22006-22723 | 718 | 9 | 0 | sched/ + conv/ + spec/ + serve/ | `adm_loan`, `adm_host_point`, `adm_stage_ms`, `rhb_slot`, `slot_grid_settle`, `keep_stopped_read`, `adm_keep_checkpoints`, `bra_kept`, `adm_find_short`, `adm_deepest_slot`, `adm_held`, `restore_tight`, `adm_saved`, `slot_restore`, `give_back`, `part`, `draft`, `adm_seat`, `adm_load_images` | - | - |
| R70 | 22724-23243 | 520 | 19 | 2 | sched/ + model/ + serve/ | `adm_prepare`, `refuse`, `no_room`, `pre`, `note`, `adm_source`, `mrope_back_to_identity`, `adm_read` | - | 1 br: q1-int-14i:2 |
| R71 | 23244-23646 | 403 | 18 | 3 | sched/ | `sync_stages` (ConvSyncScope + device_sync), `read` (checkpoint_restore/session_zero/drafter/yarn), `run`, `deeper` | - | - |
| R72 | 23647-23893 | 247 | 4 | 1 | serve/ + sched/ | `br_env_ms` + the `br_dec_*` statics + `br_gate` (BrGate), `fl_take` (the fast lane), `pre`, `adm_multi_run` | - | - |
| R73 | 23894-24776 | 883 | 13 | 0 | sched/ + serve/ | `ms`, the read-beat gate + `GateOff` + the loan sizing + the piece cap, `take`, `make_piece`, `queue_pieces`, `finish`, `at`, `cy_done` | - | - |
| R74 | 24777-25059 | 283 | 3 | 0 | sched/ | `adm_run`, `take` | - | 1 br: q1-paul-oom-followups:3 |
| R75 | 25059-25891 | 833 | 19 | 1 | mem/ + conv/ + sched/ | `ram_pressure_tick`, `park_tick`, `turn_tick`, `kv_fingerprint`, `kv_print_take/check`, `kv_verify_tick`, `eidle_tick` | - | 4 br: q1-paul-oom-followups:10,q1-int-14i:9,q1-mu-2-mac-drain:4,q1-takeover-dead-code:1 |
| R76 | 25892-26697 | 806 | 24 | 0 | serve/ + sched/ | the main `for(;;)`: `try_next_line`, `decode_turn`, `adm_run`, `refuse`, `moving`, `blocking`, `draft_of`, `solo_draft`, `state_of`, `admit` | - | 4 br: q1-takeover-dead-code:29,q1-int-14i:4,q1-qwen4-ep-build:1,q1-card-ep:1 |
| R77 | 26698-27706 | 1009 | 26 | 4 | conv/ + model/ | `put`, `upload_mrope`, `starts_with`, `yarn_skip`, `tokens_match`, `consider/consider_deep`, the conversation fetch/restore block | - | - |
| R78 | 27707-28261 | 555 | 13 | 7 | sched/ (ReadPipeline/pregrow) | `off_path`, `windows_ok`, `read_windows_pl`, `fail`, `think_before`, `read_windows`, `slot_pregrow_start`, `read_part` | - | 1 br: q1-takeover-dead-code:47 |
| R79 | 28262-28973 | 712 | 13 | 11 | sched/ + mem/ | `run`, `run1`, `give_way`, `env_on`, `piece_now`, `piped_decode` | - | 1 br: q1-int-14i:2 |
| R80 | 28974-29143 | 170 | 5 | 2 | conv/ + model/ | `pin_checkpoint`, `solo_yarn_rows`, `yarn_cross`, `ctx`, `merge_from`, `prefill_multi_test` | - | - |
| R81 | 29144-29562 | 419 | 10 | 2 | conv/ | `dev_of`, `zero_slot`, `hash_slot`, `mix/mixv/mixb`, `snap_slot`, `addf/addq`, `snap_diff`, `make_job`, `list` | - | - |
| R82 | 29563-30669 | 1107 | 14 | 7 | conv/ + mem/ | `dec_snap`, `pf`, `msd`, `hash_dev`, `hash_cells`, `kv_arrays`, `span` | - | 2 br: q1-takeover-dead-code:4,q1-int-14i:2 |
| R83 | 30670-31193 | 524 | 16 | 0 | conv/ | `on_disk`, `delta_ok`, `to_write` | - | - |
| R84 | 31194-32311 | 1118 | 39 | 17 | app/ + experts/ + spec/ + gpu/ | `read_ids`, `apply_pending`, `adapt`, `draft_next`, `pf`, the teardown (session_graphs_free, the cudaFrees, `return 0`) | - | 1 br: q1-int-14i:5 |
| R85 | 705-1152 | 448 | 19 | 0 | config/ + app/ | `Options` (~200 fields - the file's central shared state) | - | 1 br: q1-f4-picture-identity:2 |
| R86 | 6694-6817 | 124 | 15 | 2 | exec/ + platform/ | post-split stage setup: the profile ranking, the `--layer-split auto` weight trim, the NUMA placement | - | 2 br: q1-qwen4-ep-build:1,q1-card-ep:1 |
| R87 | 6818-6989 | 172 | 25 | 3 | model/ + sched/ + config/ | the sessions' sizing: CUDA0's + each stage's session carved to its layer range, the qsa elastic reset + the batch/MTP env resolution | - | - |
| R88 | 8018-8061 | 44 | 5 | 0 | sample/ + model/ + gpu/ | the logits buffer's allocation + the prefill-head alias binding + the additional contexts | - | - |
| R89 | 8062-8759 | 698 | 31 | 15 | experts/ + platform/ | the CPU expert pool + the resident arena + the pleauto tier decision + the pinning + the parallel load (`node_of`) | - | 1 br: q1-p125p-relief-log:2 |
| R90 | 8760-8898 | 139 | 26 | 0 | mem/ + conv/ + obs/ | `HostReliefScope` + the slot storage + `back_whole` + the VRAM report | - | 1 br: q1-p125p-relief-log:1 |
| R91 | 10000-10143 | 144 | 13 | 2 | spec/ + experts/ + model/ | the router copy + the lookahead drafter's setup + the expert-cache hit path + the routing trace/timing | - | - |

## 5. The collision landscape

Method (map-2's, re-run at current tips). Every q1- ref (local + remote, 1,399) was scanned for unmerged direct
generate.cpp commits (`git rev-list --count HEAD..branch -- engines/qfn/src/program/generate.cpp`): 58 refs, 45
unique tips after dedupe, minus saguaro/q1-p4-unit-9 and saguaro/q1-p4-unit-13 (the plan treats them as merged).
For each tip: `git merge-tree --write-tree --name-only HEAD tip`; CONFLICT when generate.cpp is among the conflicted
paths (a conflict in any other file does not count - q1-qwen4-ep-build's CMakeLists conflict does not touch
generate.cpp); otherwise the merged file was extracted and diffed -U0 against HEAD's version: the hunks' old-side
spans are the branch's edits in HEAD coordinates; pure insertions span (a-1, a), straddling conservatively (map-2's
convention). The 13 CONFLICT branches' spans cannot be extracted this way; their commit subjects were read instead
(table notes) - they are the merge-debt set, resolved by the manager at integration.

| branch | tip | unmerged | merge | top regions touched (lines) |
|---|---|---|---|---|
| branch | tip | unmerged | merge | top regions touched (lines) |
|---|---|---|---|---|
| q1-check-longctx-one-token | f31b320a8 | 2 | CONFLICT | - |
| q1-cuda-batch-penalties | c16754bdd | 2 | CONFLICT | - |
| q1-f10-parallel-restores | 40f58460b | 1 | CONFLICT | - |
| q1-int-140b4 | b5acf1c12 | 4 | CONFLICT | - |
| q1-int-140b5 | 71e3d1ca7 | 4 | CONFLICT | - |
| q1-metal-slot-draft-null | 670ef847a | 1 | CONFLICT | - |
| q1-mp4-metal-parallel-p1p2 | d088540b0 | 2 | CONFLICT | - |
| q1-mp5-metal-yarn | 2b944f35f | 5 | CONFLICT | - |
| q1-onemode-review-a | c35617053 | 1 | CONFLICT | - |
| q1-p125r-save-swap | 640100de0 | 1 | CONFLICT | - |
| q1-p3-delete-engine-refusals | 5af8fad5e | 1 | CONFLICT | - |
| q1-port-lookup-drafter-skip | 41f324239 | 1 | CONFLICT | - |
| q1-port-strata-c1-drafting | 0abd52eac | 1 | CONFLICT | - |
| q1-card-ep | a7e75225e | 8 | CLEAN | R33:11, R14:8, R15:8, R28:7, R60:4 |
| q1-f4-picture-identity | ea4d49e6f | 1 | CLEAN | R10:2, R27:2, R85:2 |
| q1-hip-batch-fault-grow | 87360d57d | 2 | CLEAN | R55:3, R01:2, R57:2 |
| q1-host-guarantee-l1-l2 | a20cfdc54 | 2 | CLEAN | R53:16 |
| q1-int-14i | add7138bd | 4 | CLEAN | R21:103, R20:62, R08:37, R07:10, R75:9 |
| q1-mac-arena-pressure | d93fb1afe | 1 | CLEAN | R40:3 |
| q1-mu-1-metal-ledger | c5028581d | 1 | CLEAN | R07:7, R06:4, R01:1 |
| q1-mu-2-mac-drain | 56631eddd | 1 | CLEAN | R01:6, R56:5, R75:4 |
| q1-p125p-relief-log | 6e1eaa597 | 1 | CLEAN | R89:2, R90:1 |
| q1-paul-oom-followups | 23e7a3836 | 4 | CLEAN | R75:10, R53:8, R52:4, R74:3 |
| q1-planner-metal-lines | afaeb738f | 2 | CLEAN | R32:15, R26:7, R03:2 |
| q1-port-hip-kv-graphs | 6dd3c282a | 1 | CLEAN | R36:2 |
| q1-qwen4-ep-build | 8536cb8ed | 8 | CLEAN | R33:11, R14:8, R15:8, R28:7, R60:4 |
| q1-takeover-dead-code | 8554ec56a | 1 | CLEAN | R64:129, R65:81, R54:54, R78:47, R52:35 |
| q1-turn-save-commit-miss | 05a7d4525 | 1 | CLEAN | R42:2 |
| q1-card-1215b | fc6e9fda7 | 3 | CLEAN-nochange | - |
| q1-card-1215g | fc4660176 | 3 | CLEAN-nochange | - |
| q1-card-burst-price | d51a09b80 | 1 | CLEAN-nochange | - |
| q1-disk-stall-writes | 3a4c4d998 | 1 | CLEAN-nochange | - |
| q1-hc-fuse-solo-regress | bf6f12b54 | 3 | CLEAN-nochange | - |
| q1-hc-fuse-solo-regress-2 | 4a75099c4 | 3 | CLEAN-nochange | - |
| q1-int-1312d | 1e0d5109e | 1 | CLEAN-nochange | - |
| q1-int-1312d | a8f647bf4 | 1 | CLEAN-nochange | - |
| q1-int-p40-pr1923 | ef728ea11 | 1 | CLEAN-nochange | - |
| q1-mac-beside-chunks | 80460396e | 2 | CLEAN-nochange | - |
| q1-mac-sampling | 05b31c050 | 1 | CLEAN-nochange | - |
| q1-mac-sampling | 9af1ee5cd | 1 | CLEAN-nochange | - |
| q1-pr22-review | 6d585525e | 1 | CLEAN-nochange | - |
| q1-pr23-kernel-check | 5465e4127 | 1 | CLEAN-nochange | - |
| q1-pr23-review | 36422e2b2 | 1 | CLEAN-nochange | - |
| q1-u92-merge | c2690d70e | 1 | CLEAN-nochange | - |
| q1-u92b-ik2-port | 7d0d2650b | 1 | CLEAN-nochange | - |

Notes on the CONFLICT set: q1-int-140b4/140b5 are the 1.4.0-beta.4/5 integration lines (mac-slotgive, metal-ctx-
check, grow-or-wait, p40-dense - superseded by beta.9's own history, still conflicting); q1-check-longctx-one-token
is 1.3.x (the BADM refusal-classification comments - its edits land at the takeover-path refusal sites, R57/R60
territory in HEAD coords); q1-cuda-batch-penalties touches the verifier's batch sampling (R60, stage_verifier);
q1-f10-parallel-restores the stdin reader's prefetch (R47 - so R47's zero-cell is NOT clean: f10 edits exactly
there); q1-p125r-save-swap the turn-save spool (R42's session_log_capture site); q1-onemode-review-a the
wait_commit drain (R50:16560, R76/R77's wait sites); q1-p3-delete-engine-refusals the grow path's table-exhausted
tail (R57 - re-landed as p3-qe-refusals-reland in int-14i); q1-port-lookup-drafter-skip the draft-slot wiring
(R52's active_total/sure_drafts sites); q1-port-strata-c1-drafting the SuffixDrafter's consensus lookup (the
drafter setup - R91/spec territory); q1-metal-slot-draft-null the Metal MTP residual-row copy (R32/R76);
q1-mp4/q1-mp5 the Metal --batch lift and the YaRN rotation table (R32; mp5's generate.cpp edits sit around the
adaptive tier's adapt(), R46); q1-mac-arena-pressure and q1-int-1312d are 1.3.x residue.

int-14i's spans (R21:103, R20:62, R08:37, R07:10, R75:9, R01:8, ...) are NOT new feature edits on those regions -
they are unit 9's move (R08/R20/R21-obs leave generate.cpp in int-14i's tree) plus mu-2-mac-drain's Metal seams and
the integration fixes, seen in HEAD coordinates. Once unit 9 lands (it is in int-14i), those cells empty.
q1-mu-2-mac-drain's own spans are likewise represented inside int-14i (it is merged there) - the union counts them
once per branch; treat int-14i + mu-2 as one voice at integration.

Heavy zones (do not move now): R52-R57 + R64/R65/R78 (takeover-dead-code deletes 129/81/54/47/35 lines there - the
takeover machinery is slated for deletion, M20's shape); R75 (paul-oom:10, int-14i:9, mu-2:4 - the pressure/park
ticks are where MU-2 and the OOM follow-ups work); R53 (host-guarantee:16, takeover:14, paul-oom:8); R32
(planner-metal-lines:15 + the mp4/metal-slot CONFLICT pair); R33/R14/R15/R28/R60 (qwen4-ep-build + card-ep, the
EP group's holder work); R42 (int-14i:3, turn-save:2, p125r CONFLICT); R50/R76/R77 (onemode CONFLICT's wait_commit);
R60 (cuda-batch-penalties CONFLICT). R01/R85/R10/R27/R28 (the includes, Options, usage, the preamble) stay light
this pass (f4-picture-identity:2, qwen4-ep-build:7) but remain the 18-29-branch magnets map-2 measured - M1/config
stays blocked behind P6.

Clean zones (zero across all 45 tips, CLEAN branches): R02, R09, R13, R16, R17, R22, R23, R24, R25, R30, R31
(remainder), R34, R35, R37, R38 (remainder), R41, R43, R44, R46, R47, R49, R50, R51, R59, R61 (remainder), R63
(remainder), R67, R68, R69, R71, R72, R73, R77, R80, R81, R83, R87, R88, R91 - 39 regions. Caveats: the 13 CONFLICT
branches' spans are unknown, and four of these cells are targeted by them - R47 (f10), R50/R76/R77 (onemode), R91
(port-strata-c1, likely), R52 (port-lookup). R22/R24/R35/R30 are moved/moving anyway. The genuinely available clean
surface: R16, R41, R43, R44, R49, R59, R67, R68, R69, R71, R72, R73, R81, R83 (R81 struck - device, below), R02/R09/
R13/R17/R51 (micro-leaves and the two split structs), and the device-heavy R23/R25/R34/R37/R46/R87/R88/R91.

Tip-drift robustness: the unit-8/9/10/11/12/13 branch tips are unchanged since the unit-13 reviews' survey (all
recorded at their current tips there: 9f3ca0bd4 / 67d6ad059 / 529851491 / cffc57256 / 0056e718e). int-14i's tip
moved during this pass's scan (its report commit add7138bd is the scan's tip); the conclusions are robust - int-14i
is the integrator, and its generate.cpp spans are the unit-9/mu-2/fix convergence described above.

## 6. The survey (what was struck, and why - every candidate read before the choice; line numbers current)

| candidate | struck because |
|---|---|
| R47 (serve/, stdin reader) | collision-zero across CLEAN branches, but q1-f10-parallel-restores (CONFLICT) edits exactly the stdin reader's prefetch (its lk/fetch/notify_one diff); M6 waits for f10 |
| R50 (serve/, vram_command/slot_turbo) | q1-onemode-review-a (CONFLICT) edits the wait_commit site at 16560 inside it |
| R64/R65 (conv/, persist/takeover; experts/+exec/, refill) | q1-takeover-dead-code deletes the inert SAGUARO_SLOT_TAKEOVER machinery here (R64:129, R65:81) - M20's shape: move only after the deletion lands |
| R54/R78 (give-way; pregrow) | takeover-dead-code (R54:54, R78:47); the P3 gates lifted but the deletion sits on top |
| R42 (conv/, the state half) | int-14i:3 + turn-save-commit-miss:2 + q1-p125r-save-swap (CONFLICT) edits session_log_capture's site at 13739; R83 waits for it anyway (TurnHold) |
| R74 (sched/, adm_run) | q1-paul-oom-followups:3 |
| R32/R76/R77 (slot budget; the serve loop; the solo path) | planner-metal-lines:15 (R32); the mp4/metal-slot/onemode CONFLICT trio; delete-solo landed but delete-engine-refusals (re-landed in int-14i) + the residue still shape R76/R77 - confirm survivors after int-14i (M20's own rule) |
| R60 (sample/+experts/+spec/, the verifier) | qwen4-ep-build/card-ep:4 + q1-cuda-batch-penalties (CONFLICT, the verifier's batch sampling) |
| R14/R15 (exec/, Drive) | qwen4-ep-build + card-ep:8 each (the STAGE_SERVE holder guards sit there) - R16 (the seat beside them) is clean, they are not |
| R62 pump/pipe_drain | int-14i:1 + device (the BatchStallWatch barrier is resolved by unit 9, but pump's device_sync stays - GPU-owed) |
| R63 add_main_streams / R61 remainders / R38 remainders | unit-7/4's strikes hold: device via stage_verifier's batch_launch_ready / sp.init over a stream + cudaMemGetInfo + the OnDevice guard (re-verified - R63 dev=11, R38 dev=32) |
| R31 remainders | unit-7's strikes hold: slot_drop is device; the env IIFEs are config/'s (P6's); bslot_ss feeds R81's hash_slot, which device_syncs |
| R81 the snapshot hash/diff | collision-free, but hash_slot reads bslot_ss + OnDevice + device_sync() - barrier + device (the chain above) |
| R34/R48/R88 (sample/) | device (dev 38/23/5) - unit-7's "sample/ is exhausted of device-free slices" stands; R88's logits allocation is a cudaMalloc |
| R37/R46/R89/R33/R23/R25/R87 (experts/, exec/, model/) | collision-free or light but device-dominant (dev 40/44/31/97/28/29/25): GPU-owed units for later waves; R46 also carries mp5's adapt() CONFLICT |
| R91 (spec/, the lookahead setup) | collision-free, but q1-port-strata-c1-drafting (CONFLICT) wires the SuffixDrafter's consensus lookup - the drafter setup is its territory; coordinate before any spec/ unit |
| R40/R45 (spec/) | mac-arena-pressure:3 + int-14i:1 (R40); int-14i:6 (R45) - light but real, and the M8 slice wants R69's draft half first |
| R05/R85/R10/R27/R28 (config/, app/) | the collision magnets (map-2's 18-29 branches each); M1 stays blocked behind P6; only R09+R13 (71 lines) are clean - micro-leaves, any wave-1 unit may take them |
| R02/R03/R07 (gpu/, mem/) | collision-free micro-leaves (74 + 13 lines) - available to any wave-1 unit; R03 is cudaMemGetInfo (device-typed), R02/R07 are gpu/ (not among the plan's ten target dirs) |
| R17 GpuStage / R51 BSlot | the two split structs (map 4.1): splitting them is a CHANGE, not a move - its own commit after the move, touching every capturing region; the map's Q1 (split vs wholesale) is still open. R51 is collision-free and device-free (dev=0) - the natural next big barrier, but not a move-only unit |
| R68 stage_prefill seam (model/) | 33-60 lines, collision-free, dev=2 - but it reads stages[k]->sp/ss/stream, the GpuStage barrier (R17 unmoved, Q1 open); map-2 deferred it with GPU owed; kept as a successor once R17's decision lands |
| R43 (conv/+serve/+obs/, park state + read-beat) | collision-free, dev=1 - kept as the first successor (the park-state half is conv/'s; the rhb_print half is serve/'s line protocol - a split decision, like R68's) |
| R49 (mem/, vision loan) | collision-free, M18's gate (vision-loan) lifted - but dev=16 + g_vl_slot_backed; the next mem/ unit after R03's micro-leaf, not before |
| R73/R69/R71 (sched/) | all collision-free; R73 (883) and R69 (718) are big and mix 2-4 units each; R71 (403) is the cohesive M10 core - R71 is unit 19 below, R73/R69 follow (R73 after R67/R71's seams) |

## 7. The next six units, ranked (lowest-collision first)

All six are collision-free across all 45 active tips at current tips, and none is targeted by any of the 13
CONFLICT branches (checked against each branch's diff). Within that they rank by device dependence, then barrier
value, then size. House conventions: one unit per commit; moves separate from changes; state structs hold main()'s
locals by reference (the unit-5/6/7/12 pattern); namespaces follow the tree's (strata::conv, strata::serve,
strata::exec, strata::sched - the unit-8/9/11/12/13 pattern); each move's env reads land in the unit's .cpp under
src/ (section 7.1's C5 rule).

### 7.1 The expected conflicts between the six (so they can run in parallel on one base)

The six touch disjoint regions; everything below is convergence, not semantic overlap - the keep-both/keep-all class
the unit-8/9/11/12/13 reviews already characterized, except C6:

- C1 generate.cpp's include slot (~:42-47, after the chunk_plan.hpp include): each of the six adds one include line
  - one conflict region each at integration, keep-both (the unit-8/9/11 pattern, verified in int-14h).
- C2 tools/gen_region_map.py's MOVED dict (:256-265): six appended entries - keep-all (the unit-7/8 append-after-R31
  precedent; the int-14g/int-14h convergence the unit-9 review's O2 named).
- C3 engines/qfn/CMakeLists.txt: the add_library block (~:2218-2260, where strata_spec/strata_turbo/strata_sched/
  strata_platform/strata_model/strata_mem sit) + the strata link line (:1415). Unit 14 creates a conv/ library (or
  adds to one if 18 lands first - C7), units 15/16 create src/serve/ + a serve library, unit 17 an exec/ library
  (unit 13's branch creates the same directory - whoever lands second adds files to it), unit 19 adds a file to the
  existing strata_sched. Adjacent-line convergence, keep-both.
- C4 engines/qfn/metal/CMakeLists.txt's host-source list (~:150, where unit 8 seated host_telemetry.cpp): every
  unit adding a .cpp under src/ must seat it for the Metal strata target too - the int-14h 39669772d (unit 8) and
  int-14i 3fb394dc5 (unit 9) lessons. One line each, same slot, keep-both.
- C5 config/env_reads_allow.txt: units 14/16/18/19 move (file, name) pairs - SAGUARO_KV_ROT;
  SAGUARO_BATCH_READS_DECODE_SHARE/MAX_MS/DRAIN_MS; SAGUARO_TEST_YARN_REFUSE; SAGUARO_SLOT_ADMIT_MULTI +
  SAGUARO_BATCH_READS_CHUNK + SAGUARO_BATCH_READS_DECODE_WINDOWS. Regenerate with check_env_ban --write (the
  unit-12 pattern); adjacent-line convergence, keep-all. The rule that keeps this from becoming a tools/ conflict:
  the reads land in the unit's .cpp under src/, never in an include/ header - all eight names are NEUTRAL-classified
  in tools/test_repeatable_switches.py (SAGUARO_KV_ROT@342, BATCH_READS_DECODE_*@52-54, TEST_YARN_REFUSE@714,
  SLOT_ADMIT_MULTI@84, BATCH_READS_CHUNK@51, BATCH_READS_DECODE_WINDOWS@55), and the test scans src/ only - a read
  that leaves src/ for include/ orphans its NEUTRAL entry (unit 9's int-14i lesson, 664148e76).
- C6 the one real dependency: unit 16 (R72) calls unit 15's (R67) adm_parse/AdmReq - fl_take parses its line with
  adm_parse. Run 15 before 16, or land the seam first (AdmReq + adm_parse into the serve/ header, then both units
  consume it). Every other pair is region-disjoint.
- C7 units 14+18 both land under conv/ and units 15+16 both under serve/: separate files, but if the first creates
  the directory and the library, the second adds to the same add_library/link seat (C3) - keep-both.

### 7.2 The six

**Unit 14 - conv/ (M7's second slice): R41, current 13163-13394 (~232 lines; the table's 13377 is map-2's cut -
disk_checks_of's admit lambda runs to 13394, spill_from@13395 starts R42).**
Contents: session_identity (the model/config fingerprints - sdir/model_fp/config_fp), the CkptUsage counters +
ckpt_use (the one-line-per-checkpoint-use stderr + the counters), ParkFrom/park_ss/park_draft, disk_checks_of (the
spread set + the SAVE preflight), state_of. State struct: SessionIdentityState { the model_fp/config_fp cache (the
mutable halves), CkptUsage ckpt_usage + live_since, references: o (the ~20 Options fields it reads), srcp,
cvec_digest, bslot_ss, ss, stages, slot_mtp, mtp, batch_mtp, g }. Device: none - the 2 "dev" lines are the
`#if defined(SAGUARO_USE_HIP)` backend-name strings (host preprocessor). Env: SAGUARO_KV_ROT (13217) moves with the
unit (C5). Consumes unit-10's ConvCheckpoint/CheckpointPool (in HEAD) + unit-8's sample_host_memory/ram_note (in
HEAD) + the core library's session_model_fingerprint/session_config_fingerprint/session_save_checkpoints. Makes
visible: session_identity/ckpt_use/disk_checks_of/ParkFrom - R42's admit/spill and R75's ckpt_summary consume them.
GPU owed: none. Collisions: zero across all 45 tips; no CONFLICT branch targets it (p125r's CONFLICT edit is R42's
session_log_capture site, past the boundary). Rank 1 - map-2's named successor ("M7's second slice right after
unit 10"), and the cleanest substantial region left.

**Unit 15 - serve/ (M6's line parse): R67, current 21654-21972 (319 lines).**
Contents: cy_yield_line, the AdmReq struct, adm_parse (BGEN/BGENI/GEN + the sampling keys), img_decoding, conv_place
(the conv-identity placement over strata::program::conv_identity), adm_decide, adm_take, adm_bstop, adm_lines,
read_share_set, ShareScope, read_share_now, adm_lend_covers, lent_reaches. State struct: AdmissionParseState {
references: in_shared/in_lines (R47's - cy_yield_line reads them; either leave that 5-line lambda in main or give
the unit a stdin-queue seam), vlen_pending/vlen_reclaim_pending, bs, the adm_* slot state }. Device: none (dev=0).
Env: none (env=0) - no ledger movement. Makes visible: AdmReq + adm_parse - consumed by R69/R70/R72/R73/R74/R76
(the intake seam the whole admission path parses through); this is what unblocks M6's R76 loop shell and M10's
admission moves. GPU owed: none. Collisions: zero; check-longctx-one-token's BADM edits are R57/R60's refusal sites,
not here. Rank 2 - the only dev=0 region of substance left, and the highest barrier value.

**Unit 16 - serve/ (M6's read-beat): R72, current 23647-23893 (247 lines).**
Contents: br_env_ms + the br_dec_share/max_ms/drain_ms statics + br_gate (strata::program::BrGate), fl_take (the
fast lane - its mark taken off, SAGUARO_FAST_LANE), pre, adm_multi_run. State struct: ReadBeatState { references:
bs, adm_stop_of/adm_paused/adm_reading, fast_lane_max (R32), grouped/stage_serving/stage_split_only (R28/R86), the
BrGate }. Device: light (dev=4 - fl_take's no-device-sync comment + the gate's stream wait). Env: the three
SAGUARO_BATCH_READS_DECODE_* names move with the statics (C5). Seam: consumes unit 15's adm_parse/AdmReq (C6).
GPU owed: none. Collisions: zero; no CONFLICT branch targets it. Rank 3.

**Unit 17 - exec/ (M12's leaf): R16, current 1748-1894 (147 lines).**
Contents: the StageServe fwd decl, StageServe (the CPU-lane serve thread: pool, vers[], drives[], cores, the worker
threads), StagePools (the stages sharing the engine's pool). State struct: none beyond the types - self-contained
host thread pools; the Drive/SplitDrive they serve stay (R14/R15 - qwen4-ep-build's territory). Device: none (the 2
"dev" lines are comments). Env: none. Makes visible: StageServe/StagePools - R23's StageThreads and main's stage
serve consume them; unit 13's branch creates the exec/ directory + strata_exec, so this unit seats beside it (C3/C7).
GPU owed: none. Collisions: zero - qwen4-ep-build/card-ep's STAGE_SERVE guards sit in R14/R15 (the Drive structs),
not here. Rank 4.

**Unit 18 - conv/ (M17, gate lifted): R59, current 19423-19557 (135 lines).**
Contents: yarn_fit, yarn_move, scale, slot_yarn - the YaRN K/V-row machinery (a conversation's rows move to plain
when the read needs room; the checkpoints move with them). State struct: YarnState { references: eslot_dev (R53),
fresh_room/give/gv/give_on (R54's give-way - stays in main until M15), the stages' sessions, the drafter's QsaState
source }. Device: light (dev=2 - the OnDevice guard + qsa_slot_budget_chunks; both host-side, the unit-10 pattern).
Env: SAGUARO_TEST_YARN_REFUSE (the test seam) moves with the unit (C5). Consumes strata::core's qsa_rope_yarn_* +
unit-10's ConvCheckpoint. M17's gate (p3-grow-path) is merged - the deferral is lifted. GPU owed: none. Collisions:
zero; mp5-metal-yarn (CONFLICT) is flagged - its YaRN work is the Metal rotation table + a shared header + R46's
adapt(), not slot_yarn; re-verify at merge (tips move). Rank 5.

**Unit 19 - sched/ (M10's core): R71, current 23244-23646 (403 lines).**
Contents: sync_stages (ConvSyncScope + device_sync over the stages), read (the read thread's first-time state:
checkpoint_restore / session_zero + cudaStreamSynchronize / the drafter's kv_restore + set_prompt_len / the yarn
rows), run, deeper - the ReadPipeline's read/run. State struct: ReadRunState { references: bslot_ss, stages, j (the
job - R69/R70's admission state), dr (the drafter), writers, n_st, adm_main_dev, the yarn level }. Device: dev=18 -
but every hit is a host-side sync (device_sync, cudaStreamSynchronize, OnDevice, stage_stream's cudaStream_t);
zero `<<<` in the region (verified), no kernel launch. Movable under unit 10's precedent (the CUDA-typed surface
behind the engine's compat guards - ConvSyncScope/checkpoint_restore are unit 10's, already in HEAD). GPU owed: the
G0 on CUDA/HIP after the move (the manager's - placement/behavior identity, the unit-13 pattern). Env: the three
SAGUARO_SLOT_ADMIT_MULTI / SAGUARO_BATCH_READS_CHUNK / SAGUARO_BATCH_READS_DECODE_WINDOWS reads move with the unit
(C5). Makes visible: sync_stages/read/run - R73's piece queue and R74's adm_run consume them. Collisions: zero; no
CONFLICT branch targets it. Rank 6 - the device-heaviest of the six, and the only one whose GPU-owed list is not
empty, which is why it ranks last despite being the M10 core.

Successors (not in the six), in the order the landscape supports: R43 (conv/+serve/ split - the park-state half,
159 lines, dev=1, zero), R44 (conv/, 273, dev=11, zero), R73 (sched/, 883, dev=13, zero - after R67/R71's seams),
R69 (sched/, 718, dev=9, zero - the 4-unit mix), R49 (mem/, 218, dev=16, zero - M18's gate lifted), R83 (conv/,
524, dev=16, zero - after R42's state half), R03 (mem/, 13, micro-leaf), R09+R13 (config/, 71, micro-leaves - P6's
call), R02+R07 (gpu/, 61, micro-leaves), R68 (model/, ~60 - after R17's Q1), R42 (conv/, 786 - after int-14i +
turn-save + p125r land), R51 (BSlot - the big barrier, a change not a move, the map's Q1), R17 (GpuStage - the
split decision), then the device-heavy tail (R33/R37/R46/R89/R23/R25/R87/R34/R88 - GPU-owed waves).

## 8. What is left of main(), and the realistic unit count

- main() at this base: 2916-32311 = 29,396 lines. As if units 9+13 are merged: 2760-31570 = 28,811 lines.
- The map's 64 main-internal regions (R27-R84 + R86-R91) carry 29,266 lines at HEAD; the 24 pre-main regions
  (R01-R26 + R85) carry 3,377.
- Units 1-13 (as-if) have moved ~1,150 lines out of main() (R30's 585 + R35's 289 + the R31/R38/R61/R63 slivers
  ~270) and ~1,850 out of the anonymous namespace (R04/R11/R12/R18/R19 + unit 9's R08/R20/R21-obs + R22/R24).
  main() is still ~98% itself: of the 28,811 lines it will hold after 9/13, the six units above take ~1,466, and
  ~27,300 remain inside main().
- P4 item 1's exit is main.cpp ~100-200 lines (the first map's quote of PLAN-migration). So ~27-28K lines still
  have to move.
- Realistic count: the remaining regions group by target unit as - serve/ 3-4 units (R47+R52, R67+R72 done as 15/16,
  R76 shell), conv/ 6-8 (R41 done as 14, R42, R43, R44, R51 split, R58, R59 done as 18, R64 after the takeover
  deletion, R77 state half, R80, R81, R82, R83), spec/ 3-4 (R40, R45, R60 verdicts, R69 draft half, R84 draft_next,
  R91 lookahead), sample/ 3 (R34, R48, R60 verifier, R88), sched/ 5-6 (R61/R63 remainders, R62, R71 done as 19,
  R73, R74, R55, R57, R36, R78), model/ 3-4 (R29, R39 weight half, R68, R70 read half, R87, R88 head half),
  exec/ 3-4 (R14, R15, R16 done as 17, R23, R39 p2p half, R65, R86), experts/ 3-4 (R33, R37, R46, R65 refill half,
  R89, R91 hit half), mem/ 5-6 (R03, R06, R20, R53, R66, R90, R54, R56, R49, R75), platform/ 1-2 (R25, R86 NUMA
  half), gpu/ 1-2 (R02, R07, R26), config/ 1-2 (R05, R09, R13, R85 - P6's), obs/ folded into the above, app/ 1
  (R27, R10, R84 shell - M21, last). That is ~40-50 more units at the sizes this pass has been moving (135-628
  lines, median ~300), on top of the 13 done - so ~55-65 units for all of P4 item 1, with the device-heavy tail
  (R33/R37/R46/R89/R23/R25/R87/R34/R88/R62) carrying the manager's card gates and the 13 CONFLICT branches resolved
  ahead of the zones they sit on.

## 9. Tests run and their results

- `tools/gen_region_map.py --file engines/qfn/src/program/generate.cpp --check`: rc=0 - every anchor resolves; the
  10 MOVED regions (R04/R11/R12/R18/R19/R22/R24/R31/R35/R63) resolve at their new homes; `--json` written to
  scratch/p4map3/regionmap_current.json. (The plan names this check; it passes at the base with no code changes.)
- The CPU build: `cmake -S engines/qfn -B scratch/build-cpu -DCMAKE_BUILD_TYPE=Release -DSAGUARO_BUILD_TESTS=ON`
  (cache verified: SAGUARO_ENABLE_CUDA=OFF, SAGUARO_ENABLE_HIP=OFF) rc=0, then `cmake --build scratch/build-cpu
  -j 32` rc=0 - 154 targets built, zero warnings, zero errors (scratch/p4map3/cpu_build.log). No test modules are
  named by the plan, so ctest was not run; no engine, no GPU binary, no nvidia-smi.
- The re-anchoring verification (section 3): the tool's anchors vs the mapped ranges - all inside; the four sanity
  anchors (int main, Options, serve loop, file end) exact.
- The branch scan + 45 merge simulations (sections 3, 5): scratch/p4map3/scan_branches.sh (58 refs), simulate.py
  (13 CONFLICT / 17 CLEAN-nochange / 15 CLEAN-with-spans); the P3 merge-status re-verification (12 branches,
  `git merge-base --is-ancestor`).
- No code was edited, so nothing else needed running.

## 10. GPU work left to the manager (listed, not run)

- Unit 19 (R71, the ReadPipeline's read/run): the G0 on CUDA/HIP after the move - the region's device_sync/
  cudaStreamSynchronize/OnDevice surface is host-side only, but the move is the manager's card gate (the unit-13
  pattern: placement/behavior identity on the card).
- Unit 13's standing G1 (the on-card split-plan identity after R30's move) and unit 9's standing list (the HIP
  gfx906/gfx1201 hipcc builds, Metal/macOS, Windows clang-cl, the SAGUARO_QFN=ON parent build) - unchanged from
  their branches' reviews; int-14i already seats obs/batch_stall.cpp for Metal (3fb394dc5).
- The successors that carry device debt (not ranked now): R33/R37/R46/R89/R23/R25/R87/R34/R88/R62 (dev 13-97);
  R81/R63/R61/R38 remainders (the OnDevice/device_sync chains); R68 (cudaStream_t-typed, behind R17's decision).
- The 13 CONFLICT branches need the manager's merge decisions when their jobs land (section 5's table: the
  1.3.x/Metal residue, the beta.4/5 integration lines, f10, p125r, onemode, delete-engine-refusals' re-land, the
  two port-* branches).
- The CUDA sm_75 build of any unit that adds a .cpp under src/ (the house compile check, the manager's - the agents
  have no nvcc on PATH).

## 11. Open questions

1. R17 `GpuStage` (1895-1918, 24 lines, collision-free): the first map's Q1 is still open - move the type wholesale
   (unblocking R68, R29, R39, R87) or wait for the 4.2 split across model/+experts/+exec? Unit 19's state struct
   holds `stages` by reference and does NOT need the type moved; the question gates the successors, not the six.
2. Unit 15/16 ordering (C6): run R67 before R72, or land the AdmReq/adm_parse seam first? The manager's call -
   both shapes are in section 7.1.
3. Base for the six: rel-140b9 + units 9/13 (this report's as-if) or int-14i (which already carries unit 9 plus
   five more merges)? Recommendation: int-14i (or its landing) - starting units 14-19 on rel-140b9 without unit 9
   means R08/R20/R21 are still in main() and the obs/ library does not exist yet.
4. The Wave-4 deferrals are lifted (every P3 gate merged) but the zones are not empty: takeover-dead-code (R54/
   R64/R65/R78), paul-oom (R75), host-guarantee (R53), mu-2/int-14i (R56/R75). Re-score when those land; the
   give-way/pressure zone (R54-R57, R75) is still not the place.
5. R51 `BSlot` (16668-16764, 97 lines, dev=0, collision-free): the big barrier (conv::Record + sched::Row, map
   4.1). A split is a change, not a move - its own commit after the move, touching every capturing region. When?
   It gates R77's state half and R83's TurnHold chain.
6. R91 + q1-port-strata-c1-drafting: the drafter-wiring branch (CONFLICT) may touch R91's lookahead setup. Before
   any spec/ unit (M8's remainders), confirm with that branch's landing.
7. kAutoLendPct (the first map's Q2) resolves itself with units 12/13: R30's region-local definition moved to
   split_search.cpp (unit 13) and R35's to chunk_plan.cpp (unit 12); the two generate.cpp readers (the probe's
   kPct and the LEND_PCT read that stayed with unit 12's state) are the only ones left in main. No action needed -
   recorded so the question is not re-asked.
8. The 1.3.x residue (check-longctx-one-token, port-lookup-drafter-skip, mac-arena-pressure, int-140b4/b5,
   int-1312d): outside the 1.4 active set. If that line revives, re-run the scan (scratch/p4map3/scan_branches.sh
   + simulate.py are the record).

## 12. Rules checked / constraints honoured

- CPU-only: no GPU binary, no engine run, no nvidia-smi. The CPU build configured and built with CUDA/HIP OFF
  (cache verified). Unattended: no questions asked.
- Stayed in the worktree: every artifact is under scratch/ or is this report; no path outside it read, listed or
  written. Relative paths only; no `cd`, no `cd ..`.
- No `git stash`, no `pkill -f`/`pgrep -f`, no sub-agents, no push.
- Named paths only for `git add` (this report, force-added per the house pattern - the shared exclude names it);
  never `git add -A`. No attribution lines; plain commit message.
- serve/qfn_engine.py untouched (no code was edited at all). The plan names no test modules; the two named checks
  (gen_region_map --check, the CPU build) were run, one at a time.
- Commit structure: the plan has no numbered steps; the deliverable is this one report, committed once (the
  map-2 precedent).