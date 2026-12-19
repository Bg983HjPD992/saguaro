# REPORT-p4-split-map-2.md - P4 item 1's second map pass: what is left in QFN main() after p4 units 1-7

Base: p4-unit-7 (618d88c56b), branch saguaro/q1-p4-split-map-2. The first map (docs/dev/P4-SPLIT-MAP.md on the
unmerged saguaro/q1-p4-split-map branch; copy at scratch/P4-SPLIT-MAP.md) was built at int-14b (8136ddd990,
31,410 lines, 91 regions, move order M1-M21). This pass re-anchors every region at current lines, measures
device/env density, scores collision risk against the active 1.4 branches by merge simulation at their current
tips, strikes or ranks every candidate slice, and names the next six units with their state structs. Map only -
no code moves, no files changed but this report (plus scratch/ artifacts).

## 1. What changed since the first map

- generate.cpp: 31,410 -> 31,271 lines (-139). The base->HEAD diff is 15 hunks: twelve from p4 units 1-7, plus
  p3-binding-probe step 3 (dd423717c1, +17 lines at current 8463-8485, inside R90 - the per-device binding
  probe's one load line; it merged into this line after the first map's base, so R90's first-map description
  gains it).
- Units 1-7 moved out (paths verified): R04 `df2_vram_note` + R11 `chain_tail`/`extra_sources_*` ->
  `strata/spec/draft_glue` (361cebfd63); R12 `Turbo` + `turbo_*` + `g_turbo_*` -> `strata/turbo/registry`
  (8b068d1acd); R31 `batch_groups_for` + `slots_in_windows` (b896b976b7) and `resolve_groups_auto` (3447e0182f),
  R38 `prompt_pool_of` -> `PromptPoolState` (4185c9968f), R61 `stage_quiet` -> `StageQuietState` (34ea2bb086),
  R63 `decode_turn` -> `DecodeTurnState` (88d2af8fc6) - all into `strata/sched/group_policy`. The three state
  structs are now main()'s: PromptPoolState@11781, StageQuietState@19393, DecodeTurnState@19762.
- p3-line-protocol verified merged: `git rev-list --count HEAD..saguaro/q1-p3-line-protocol --
  engines/qfn/src/program/generate.cpp` = 0. The first map's "line-protocol" P3 flags (R43/R47/R56/R67/R69/R72)
  are in-HEAD history, not future collision risk. The active set for this pass is exactly the 32 branches with
  unmerged direct generate.cpp commits in the 1.4 line (section 5).
- New in this pass: current-line ranges for all 91 regions (section 3-4), per-region device/env density,
  collision scores from 32 merge simulations at current tips, a strike-or-rank survey of every candidate
  (section 6), and the ranked next six units with state structs (section 7). Unit 7's hand-off said it all:
  "M10 is exhausted of collision-free, device-free, self-contained slices - the next unit needs a fresh map
  pass." This is that pass.

## 2. Files

- `REPORT-p4-split-map-2.md` - this report. Force-added: the shared info/exclude names this exact file
  (`git check-ignore -v` confirms); the house pattern for reports.
- No source file changed. scratch/ artifacts (all under scratch/, per the constraint):
  - `scratch/P4-SPLIT-MAP.md` - the first map, via `git show saguaro/q1-p4-split-map:docs/dev/P4-SPLIT-MAP.md`
    (docs/dev/ does not exist in this worktree; the map lives only on that unmerged branch).
  - `scratch/p4/gen_region_map.py` + `scratch/p4/test_gen_region_map.py` - the house re-anchoring tool and its
    unit test, extracted from the split-map branch; `scratch/p4/regionmap_current.{json,txt}` - tool output.
  - `scratch/p4/base_generate.cpp` - the file at 8136ddd990 (the diff/shift model's other side).
  - `scratch/p4/region_report.py`, `final_table.py`, `region_table2.md`, `final_table.md` - this pass's table
    builders and outputs.
  - `scratch/p4/hunk_scan.sh`, `scan_list.txt`, `hunks/*` - the merge simulations. `hunks/*.spans2` are the
    corrected HEAD-coordinate spans used by every collision number here; the first-generation `*.spans` had an
    awk sign bug (negative starts) and are superseded.
  - `scratch/p4/{unmerged_gen_all.txt,unmerged_gen_log.txt,commit_branches.txt,branch_summary.py,direct_summary.py,coverage_check.py,q1_branches.txt}` - the branch-scan evidence.

## 3. The shape of generate.cpp at this base

31,271 lines. `int main` @3167; the serve loop's `for (;;) {` @24454; the file ends at 31271 (teardown, R84).

Old->current mapping. The first map's ranges are at base 8136ddd990. The 15 base->HEAD hunks (old start, delta):
30:+2, 43:+2, 155:+1 (the units' includes), 265:-16 (R04's move), 1503:-111 (R11+R12's moves), the R31 cluster
7011:-16 / 7035:+6 / 7042:0 / 7057:-17 / 7100:0 / 7121:-13 (units 3-4 plus call-site rewrites), 8625:+17
(binding-probe), 11919:+4 (unit-5), 19527:+5 (unit-6), 19891:-3 (unit-7); the remaining hunks are zero-delta
call-site rewrites. The piecewise shift therefore runs +5 / -11 / -122 / (-138..-162 inside the R31 cluster) /
-162 / -145 / -141 / -136 / -139 across the file. The model reproduces every measured anchor: int main
3289->3167 (-122), Options 684->673 (-11), file_tier_activity 2043->1921 (-122), bslot_ss 7077->6928 (-149),
slot_drop 7172->7010 (-162), xcache 8648->8503 (-145), graphs_stale 9865->9720 (-145), ram_upload
12197->12056 (-141), stage_verifier 18873->18732 (-141), pump 19558->19422 (-136), persist_slot 19947->19808
(-139), read_ids 30294->30155 (-139).

Tool re-anchor. `tools/gen_region_map.py` (extracted; its 23-test unit test passes, 4 skipped) re-anchored 86
of 91 regions; exactly 5 anchors are MISSING - `df2_vram_note` (R04), `chain_tail` (R11), `Turbo` (R12),
`batch_groups_for` (R31), `decode_turn` (R63) - exactly the definitions units 1-7 moved out. The R38/R61
manifest anchors (`init_prompt_paths`/`regroup`) survived units 5-6, so those regions re-anchor clean. rc=1 is
the expected outcome; nothing else moved.

Counts: 91 first-map regions; 3 fully moved (R04/R11/R12); 4 partial remainders in the file (R31 6892-7038,
R38 11774-12055, R61 19341-19421, R63 19760-19807); 88 regions have lines; 44 of those 88 are collision-free
across all 32 active branches (section 4's empty collision cells).

## 4. The region map

Columns: `cur` = current HEAD range (first-map range + the shift model; regions whose old boundaries fell
inside moved hunks are pinned by hand: R03 260-272, R10 1155-1494, R31 6892-7038, R38 11774-12055, R61
19341-19421, R63 19760-19807). `dev` = lines matching `cuda|CUDA|Cuda|\.dev\b|[Dd]evice` (the house grep).
`env` = lines containing `getenv`. `unit`/`state`/`contents` carried from the first map (units 1-7 changed only
the moved rows). `collisions` = union of the 32 branches' old-side hunks in HEAD coordinates (merge-tree
simulations, `hunks/*.spans2`); `worst` lists the top four branches by lines touched; an empty cell means zero
across all 32. MOVED rows name the unit that took the region.

| Reg | cur | lines | dev | env | unit | contents (first map) | state / captured locals (first map) | collisions (worst:lines) |
|---|---|---|---|---|---|---|---|---|
| R01 | 1-245 | 245 | 6 | 0 | platform/ (dissolves) | includes + `strata::metal_engine` fwd decls (6-10, 206) | - | int-14e:15,layer-pause-reuse-zero:11,rocm-pressure-swap:9,p3-delete-solo-session:9 |
| R02 | 246-259 | 14 | 1 | 0 | gpu/ | `under_wddm` (245) | static `dxg` | - |
| R03 | 260-272 | 13 | 3 | 0 | mem/ | `vram_free_note` (255) | `cudaMemGetInfo` | - |
| R04 | MOVED | - | - | - | spec/ | `df2_vram_note` (272) | `geo::kQwen4` | MOVED unit-1 -> spec/draft_glue |
| R05 | 273-449 | 177 | 2 | 16 | config/ | `host_vram_main_env`, `elastic_slots_mode/give/idle`, `elastic_slots_env`, `elastic_idle_seconds/fast`, `mt... | read-once `static` env caches | rocm-pressure-swap:2,qwen4-ep-build:2,p3-vision-loan-engine:2,p3-step-overhead:2 |
| R06 | 447-514 | 68 | 14 | 2 | mem/ | `pin_blobs_on`, `adapt_copy_h2d`, `pin_blobs`, `unpin_blobs` | pinned blob vectors | - |
| R07 | 515-561 | 47 | 0 | 2 | gpu/ (Metal) | `metal_vram_parts` (526), `pipe_dbg_env` (613 is below - Metal only here) | window_vram_parts | - |
| R08 | 562-672 | 111 | 12 | 3 | obs/ + exec/ | `BatchStallWatch` (573), `BatchStallPhase` (603), `SwapHome` (630) | stall scopes; SwapHome's `cache` ptr | - |
| R85 | 673-1103 | 431 | 18 | 0 | config/ + app/ | `Options` (684) | `Options o`: all ~200 fields - the file's central shared state (4.1's first row), read by nearly every region | rocm-pressure-swap:2,p3-vision-loan-engine:2,p3-step-overhead:2,p3-setup-validity:2 |
| R09 | 1104-1154 | 51 | 0 | 0 | config/ | `apply_repeatable` (1125), with its doc-comment block (1116-1124) | `Options o` | - |
| R10 | 1155-1494 | 340 | 17 | 0 | app/ | `usage` (1166) | - | rocm-pressure-swap:2,p3-vision-loan-engine:2,p3-step-overhead:2,p3-setup-validity:2 |
| R11 | MOVED | - | - | - | spec/ | `chain_tail` (1507), `extra_sources_reset/append` (1516/1519) | suffix drafter; extra sources | MOVED unit-1 -> spec/ |
| R12 | MOVED | - | - | - | turbo/ | `Turbo` (1527), `turbo_key/turbo_repick_on/turbo_drop_of/turbo_skip_of` (1532-1616) | `Turbo`, g_turbo_* | MOVED unit-2 -> turbo/ |
| R13 | 1495-1514 | 20 | 0 | 0 | config/ | `parse_i64_list` (1617) | - | - |
| R14 | 1515-1684 | 170 | 0 | 0 | exec/ | the `StageServe` fwd decl (1637) + the Drive comment (1638), `Drive` (1639), `SplitDrive` (1706) | jobs, host_res, pool, stage | qwen4-ep-build:8 |
| R15 | 1529-1676 | 148 | 0 | 0 | exec/ | `drive_pool`, `drive_pool_multi`, `drive_fold`, `drive_sync`, `drive_pool_stage`, `drive_pool_split` (1651-... | Drive, expert jobs | qwen4-ep-build:8 |
| R16 | 1685-1831 | 147 | 2 | 0 | exec/ | `StageServe` (1808), `StagePools` (1906) | pool, vers, drives, cores, thread | - |
| R17 | 1832-1855 | 24 | 7 | 0 | model/+experts/+exec (split) | `GpuStage` (1954; the struct closes at 1977 - the review's N1: 1978-1986 was swallowed by the stated end) | see 4.1 | - |
| R18 | 1856-1920 | 65 | 0 | 0 | platform/ | `ram_note` (1981, host-memory telemetry - the review's N1: it belonged to no region; platform/ beside the M... | host-memory reading | - |
| R19 | 1921-2081 | 161 | 3 | 2 | platform/ | `file_tier_activity` (2043), `disk_wait_thread_count` (2090), `stage_text` (2108), `on_rotational_disk` (21... | disk/IO probes | - |
| R20 | 2082-2144 | 63 | 0 | 0 | mem/ | `g_req_vram_free_mib` (2204), `kVramSafeMib` (2207) | atomic VRAM free | - |
| R21 | 2087-2265 | 179 | 20 | 5 | obs/ + experts/ | `stall_report` (2209), `mem_mark` (2267), `adapt_nowait/lag/overlap/evict_sync` (2286-2333), `res_check` (2... | stall report; residency check | - |
| R22 | 2266-2493 | 228 | 22 | 2 | conv/ | `JobThread` (2388), `fnv1a` (2481), `conv_state_sizes` (2489), `ConvStreams` (2500), `ConvSyncScope` (2514)... | checkpoints, conv streams | - |
| R23 | 2494-2900 | 407 | 28 | 4 | exec/ | `StageThreads` (2616) | stage worker threads | - |
| R24 | 2568-2651 | 84 | 0 | 0 | model/ | `load_control_vectors` (2690) | control vectors | - |
| R25 | 2652-2956 | 305 | 29 | 4 | platform/ + exec/ | `pcie_auto_split_ok` (2774), `pcie_fast_link_enabled` (2787), `g_last_h2d_gbps` (2856), `probe_pcie_h2d_gbp... | PCIe probes, pool affinity, the warm-thread globals | - |
| R26 | 2957-3166 | 210 | 45 | 4 | gpu/ + platform/ + obs/ | `ple_direct_rows_per_s` (3079), `prime_hw_queues` (3113), `batch_graph_layouts` (3169), `wide_window_cap` (... | device state, traces | rocm-pressure-swap:2,p3-vision-loan-engine:2,p3-step-overhead:2,p3-pregrow-wiring:2 |
| R27 | 3167-3728 | 562 | 16 | 9 | app/ + serve/ + gpu/ | main start: log-async (3291), build stamp (3342), kernel preload (3359), `--gpu` (3373), stdout fd swap (38... | `Options o`, the log queues | rocm-pressure-swap:4,p3-vision-loan-engine:4,p3-step-overhead:4,p3-setup-validity:4 |
| R28 | 3728-5478 | 1751 | 130 | 35 | config/ + exec/ | flag resolution: layer split (4045), primary device (4034), prefill (3933), `pcie_balance` (4757), `add_for... | `Options o`, device lists | qwen4-ep-build:7,rocm-pressure-swap:2,p3-vision-loan-engine:2,p3-step-overhead:2 |
| R29 | 5478-5950 | 473 | 56 | 9 | model/ | `take` (5636, the PLE hash constants read from the model file - cited under R28 before the review's N4; 563... | `GpuStage wt/dense/head`, `ss` | prefill-pipe-stale:7,prefill-pipe-explore:7,int-14e:7,qwen4-ep-build:2 |
| R30 | 5951-6578 | 628 | 21 | 10 | exec/ | the split search: `gdn_snapshot_bytes` (6073, cited under R29 before the review's N4; it is this region's f... | `GpuStage` rooms, `Options o` | - |
| R86 | 6579-6702 | 124 | 15 | 2 | exec/ + platform/ (+experts/ model/) | post-split stage setup: the profile ranking (6701-6718), `--layer-split auto`'s stage-weight trim (6719-674... | `profile`/`profile_all`, the stages' weights, this thread's NUMA mask | qwen4-ep-build:1 |
| R87 | 6703-6875 | 173 | 25 | 3 | model/ + sched/ + config/ | the sessions' sizing: CUDA0's + each stage's session carved to its layer range (6825-6989), the qsa elastic... | `stages`' sessions (`session_init`/`session_bytes`), `Options o`'s batch knobs, the env reads | - |
| R31 | 6892-7038 | 147 | 3 | 2 | sched/ + conv/ | `batch_groups_for` (7014), `slots_in_windows` (7064), `slot_drop` (7172), `bslot_ss` (7077) | batch groups, `bslot_ss` | - |
| R32 | 7039-7638 | 600 | 44 | 10 | conv/ + spec/ + mem/ + sched/ | the slot-budget / give-order / solo-mode / MTP / fast-lane resolution (7201-7391), `fast_lane_max` (7392), ... | the slot budget, `give_order`, the solo session, MTP | int-14e:8,port-spec-pipe:4,root-ckpt-batch:2,rocm-pressure-swap:2 |
| R88 | 7639-7682 | 44 | 5 | 0 | sample/ + model/ + gpu/ | the logits buffer's allocation + the prefill-head alias binding + the additional contexts (7833-7843) | `d_logits`, `prefill_head_alias_bound`, `native_head`, the remote contexts | - |
| R89 | 7683-8363 | 681 | 31 | 15 | experts/ + platform/ | the CPU expert pool + the resident arena + the pleauto tier decision (`pleauto::decide`/`rebuild`) + the pi... | the arena, the tier's RAM/direct split, the pinned share, each card's NUMA node | - |
| R90 | 8364-8502 | 139 | 26 | 0 | mem/ + conv/ + obs/ | `HostReliefScope` (8526) + R4's slot storage (8557) + `back_whole` (8590) + the VRAM report (8636-8647) | the host relief, the slot storage, the sessions' elastic state, the device notes | - |
| R33 | 8503-9555 | 1053 | 93 | 16 | experts/ | `xcache` (8648), `shrink_to` (9084), `cache_bytes` (9114), `read_batch` (9238), `fill_sized` (9367), `fill_... | `xcache`, the VRAM fill, the helper caches | qwen4-ep-build:11,int-14e:4 |
| R91 | 9556-9699 | 144 | 13 | 2 | spec/ + experts/ + model/ | the router copy + the lookahead drafter's setup (`SAGUARO_LOOKAHEAD_K`, 9705-9712) + the expert-cache hit p... | `lookahead`, the routers, the hit path, the trace/timing files | - |
| R34 | 9700-10370 | 671 | 38 | 2 | sample/ + model/ + experts/ + obs/ | the graphs' section comment + the capture re-capture (9845-9864), `graphs_stale` (9865), `run_head` (9917),... | `d_logits`, the head, graphs, residency, the --stats accumulators | - |
| R35 | 10371-10712 | 342 | 2 | 7 | mem/ + sched/ | the bytes->slots comment (10516-10517), `slots_from_bytes` (10518), `bytes_from_slots` (10531), `lend_slots... | chunk/lend planning | - |
| R36 | 10713-10951 | 239 | 20 | 2 | mem/ + conv/ | `kvg_start` (10858), `kvg_ensure` (10876), `heat` (10898), `freeable` (10904), `kvg_trim` (11003) | the elastic K/V, the cache heat | - |
| R37 | 10952-11780 | 829 | 40 | 21 | experts/ | `adapt_async_off` (11097), `decide_split_ring` (11123), `share_default_ok` (11417), `cache_slots_for` (1159... | the split ring, the cache slots | prefill-pipe-stale:2,prefill-pipe-explore:2,int-14e:2 |
| R38 | 11774-12055 | 282 | 32 | 8 | sched/ | `prompt_pool_of` (11922), `init_prompt_paths` (11923), `own_fits` (11963) | the prompt pools | - |
| R39 | 12056-12559 | 504 | 93 | 2 | model/ + turbo/ + exec/ | `ram_upload` (12197), `fold_skip_usage` (12247), `turbo_take` (12290), `stage_ver` (12314), `pcie_num_of` (... | the RAM upload, turbo, stage versions, P2P | qwen4-ep-build:2 |
| R40 | 12560-12959 | 400 | 34 | 4 | spec/ + sched/ | `free_slot_mtp_rows` (12701), `pl_prepare` (12869), `pl_drain` (12891), `adopt_msg_tail` (12960), `drop` (1... | MTP rows, the prefill pipeline | int-14e:25,rocm-pressure-swap:23,p3-foreign-pressure:23,p3-delete-solo-session:23 |
| R41 | 12960-13174 | 215 | 2 | 1 | conv/ + spec/ | the `sdir` / `model_fp` / `config_fp` declarations (13101-13107), `session_identity` (13108), `ckpt_use` (1... | session identity, checkpoints, park state | - |
| R42 | 13175-13960 | 786 | 18 | 6 | conv/ + sched/ + spec/ | `admit` (13316), `spill_from` (13334), `state_keep` (13479), `state_key/run_print/print/note/check` (13489-... | the conversation state, spill/park, the draft | - |
| R43 | 13961-14119 | 159 | 1 | 0 | conv/ + serve/ + obs/ | `live_from_checks` (14102), `park_current` (14126), `pp_host_point` (14160), `pp_stage_ms` (14168), `pp_run... | park state, read-beat lines | - |
| R44 | 14118-14390 | 273 | 11 | 2 | conv/ + gpu/ | `nonfinite_hit` (14259), `imgs_below` (14271), `gpu_sync_ok` (14297), `main_writers` (14306), `checkpoint_a... | non-finite logits, writers, checkpoints | - |
| R45 | 14391-14951 | 561 | 54 | 13 | spec/ + mem/ + experts/ | the `SAGUARO_SPLIT_MTP_BATCH` preamble (14532-14536), `prompt_draft_kv` (14537), `env_i` (14686), `pcie_aut... | the draft K/V, the residency upload | - |
| R46 | 14952-15542 | 591 | 44 | 2 | experts/ | `adapt` (15093), `home_of` (15130), `a_env/due/mark/pick/back/from/in_one/choose/copy_in/post_batch/stage_i... | the adaptive tier state machine (heat, pending, astate, aswaps) | - |
| R47 | 15543-15759 | 217 | 9 | 2 | serve/ | `StdinShared` (15689), the stdin reader thread + `getline_fd` (15724), `next_line` (15790), `tr` (15822) | StdinShared, the lines queue | rocm-pressure-swap:4,p3-vision-loan-engine:4,p3-delete-solo-session:4,p3-delete-engine-refusals:4 |
| R48 | 15760-16131 | 372 | 23 | 4 | serve/ + mem/ + spec/ + sample/ | `env_on` (15901), `vram_line` (16036), `mtp_on` (16080), `slot_state` (16089), `sample` (16144) | the VRAM line, MTP, the slot state, batch sampling | rocm-pressure-swap:59,p3-foreign-pressure:59,p3-delete-solo-session:59,p3-delete-engine-refusals:59 |
| R49 | 16132-16349 | 218 | 16 | 5 | mem/ (vision loan) | `vl_mapped` (16273), `vl_mtp_on` (16277), `vl_slotf` (16284), `vl_add` (16291), `vl_split` (16330), `relend... | `g_vl_slot_backed`, the lend | - |
| R50 | 16349-16567 | 219 | 7 | 0 | serve/ + turbo/ + sched/ | `vram_command` (16490), `slot_turbo` (16672), `adm_first` (16693) | the VRAM command, the slot turbo, admission | int-14e:8,int-14d:6,rocm-pressure-swap:4,p3-pregrow-wiring:4 |
| R51 | 16470-16529 | 60 | 0 | 0 | conv/ + sched/ (split) | `BSlot` (16611), `bs` (16666), `slot_skip_live` (16670) | see 4.1 | int-14e:8,int-14d:6,rocm-pressure-swap:4,p3-pregrow-wiring:4 |
| R52 | 16568-16833 | 266 | 3 | 4 | obs/ + sched/ + serve/ | `bdone_stats` (16709), `bdone_say` (16734), `batch_stat_line` (16763), `report_batch_window` (16844), `plan... | batch telemetry, the slot plan, the line reader | int-14e:3,p5-ranks:2,int-14d:2,port-spec-pipe:1 |
| R53 | 16834-17199 | 366 | 31 | 1 | mem/ + obs/ + conv/ | `direct_slot_copy` (16975), `sync_all` (16978), `failed` (16988), `eslot_dev` (17028), `slot_mem_note` (170... | the slot memory notes, the budget | root-ckpt-batch:3,prefill-pipe-stale:3,prefill-pipe-explore:3,int-14e:3 |
| R54 | 17200-17522 | 323 | 33 | 0 | mem/ (Broker/give-way) | the loan-reach comment (17341), `give_top` (17342), `give_upload` (17347), `give_body` (17364), `freeable` ... | `give_floor` 17084, the cache, the heat | rocm-pressure-swap:179,p3-vision-loan-engine:179,p3-step-overhead:179,p3-pregrow-wiring:179 |
| R55 | 17523-17799 | 277 | 17 | 1 | experts/ + sched/ | the `SAGUARO_XCACHE_VERIFY` preamble (17664-17668), `xcache_verify` (17669), `slot_fit` (17740), `fits` (17... | the cache verify, the slot fit | p3-grow-path:12,int-14e:12 |
| R56 | 17800-18309 | 510 | 31 | 3 | mem/ + conv/ | the `env_mib` helper + the VRAM-floor constants + the give-way/vlen setup comment (17941-18020), `vlen_cons... | the give-way step, the K/V window, elastic idle | rocm-pressure-swap:132,p3-delete-solo-session:132,p3-delete-engine-refusals:132,p3-conformance-review:132 |
| R57 | 18310-18479 | 170 | 10 | 0 | sched/ | `slot_admit_fit` (18451), `slot_end` (18547), `slot_grow_or_end` (18582) | the admission fit, the grow-or-end | int-14e:74,p3-grow-path:65,p3-delete-engine-refusals:25,root-ckpt-batch:23 |
| R58 | 18478-18630 | 153 | 21 | 0 | conv/ | `copy_to_slot` (18619), `copy_from_slot` (18672), `copy_slot_into` (18729) | the state copy | - |
| R59 | 18631-18731 | 101 | 2 | 1 | conv/ + model/ | `yarn_fit` (18772), `yarn_move` (18789), `scale` (18804), `slot_yarn` (18835) | the YaRN K/V rows | root-ckpt-batch:3,prefill-pipe-stale:3,prefill-pipe-explore:3,int-14e:3 |
| R60 | 18732-19340 | 609 | 13 | 3 | sample/ + experts/ + spec/ | `stage_verifier` (18873), `gm` (19041), `adapt_land` (19050), `fl_dump_first` (19085), `fl_verdict` (19108)... | the verifier, the fold verdicts | port-spec-pipe:22,int-14e:19,qwen4-ep-build:4,p3-grow-path:2 |
| R61 | 19341-19421 | 81 | 0 | 0 | sched/ | `regroup` (19482), `landed` (19493), `group_active` (19514), `end_slots_vram` (19535) | the decode groups | port-spec-pipe:2,int-14e:2 |
| R62 | 19422-19756 | 335 | 14 | 0 | sched/ | `pump` (19558), `lane_in` (19718), `pipe_drain` (19888) | the decode groups, the lane, the pipe | int-14e:15,port-spec-pipe:13,rocm-pressure-swap:2,p3-vision-loan-engine:2 |
| R63 | 19760-19807 | 48 | 11 | 0 | sched/ | `decode_turn` (19896), `add_main_streams` (19928) | the decode turn | - |
| R64 | 19808-20014 | 207 | 21 | 0 | conv/ | `persist_slot` (19947), `takeover_save/restore/land/tick` (20031-20149) | the persist, the takeover | - |
| R65 | 20015-20343 | 329 | 11 | 4 | experts/ + exec/ | `launch` (20154), `refill_issue/wait/one/refill/refill_lazy` (20340-20429) | the refill | qwen4-ep-build:1 |
| R66 | 20344-20581 | 238 | 7 | 8 | mem/ (loans) | `lend_want` (20483), `stage_covers` (20497), `lend` (20509) | the lend | p3-grow-path:2,int-14e:2 |
| R67 | 20582-20805 | 224 | 0 | 0 | serve/ + sched/ | `cy_yield_line` (20721), `adm_parse` (20741), `adm_decide` (20819), `pre` (20827), `adm_take` (20865), `adm... | the BGEN/admission lines | int-14e:7,p5-ranks:6,int-14d:4,p5-conv-identity:3 |
| R68 | 20806-20838 | 33 | 2 | 1 | model/ + sched/ | `stage_prefill` (20945), `stage_ss` (20946), `stage_stream` (20947), `stage_writers` (20962) | the prefill, the stage state | - |
| R69 | 20839-21529 | 691 | 9 | 0 | sched/ + conv/ + spec/ + serve/ | `adm_loan` (20978), `adm_host_point` (21098), `adm_stage_ms` (21106), `rhb_slot` (21109), `slot_grid_settle... | the admission, the restore, the draft, the loan | int-14e:22,root-ckpt-batch:16,int-14d:4,layer-pause-reuse-zero:3 |
| R70 | 21530-22019 | 490 | 19 | 1 | sched/ + model/ + serve/ | `adm_prepare` (21669), `refuse` (21678), `no_room` (21684), `pre` (21700), `note` (21710), `adm_source` (21... | the admission prepare/read, the refusal | layer-pause-reuse-zero:12,int-14e:7,root-ckpt-batch:5,p3-grow-path:2 |
| R71 | 22020-22372 | 353 | 16 | 3 | sched/ | `sync_stages` (22159), `read` (22170), `run` (22214), `deeper` (22347) | the stage sync, the read/run | layer-pause-reuse-zero:9,root-ckpt-batch:8,int-14e:8 |
| R72 | 22373-22618 | 246 | 4 | 1 | serve/ + sched/ | `br_env_ms` (22512), `fl_take` (22526), `pre` (22542), `adm_multi_run` (22654) | the read-beat, the multi-admission | int-14e:3,p5-ranks:2,int-14d:2,p3-grow-path:1 |
| R73 | 22619-23462 | 844 | 13 | 0 | sched/ + serve/ | `ms` (22758), the read-beat gate + `GateOff` (22807) + the loan sizing + the piece cap (22758-22905), `take... | the piece queue, the read-beat gate, the loan | int-14e:23,root-ckpt-batch:21,rocm-pressure-swap:2,p3-vision-loan-engine:2 |
| R74 | 23463-23721 | 259 | 4 | 0 | sched/ | `adm_run` (23602), `take` (23720) | the admission run | int-14e:10,rocm-pressure-swap:8,p3-foreign-pressure:8,p3-delete-solo-session:8 |
| R75 | 23722-24453 | 732 | 16 | 1 | mem/ + conv/ + sched/ | `ram_pressure_tick` (23861), `park_tick` (23951), `turn_tick` (24199), `kv_fingerprint` (24232), `kv_print_... | the pressure/park/turn/K/V ticks | int-14e:124,rocm-pressure-swap:114,p3-delete-solo-session:112,p3-delete-engine-refusals:112 |
| R76 | 24454-25246 | 793 | 24 | 0 | serve/ + sched/ | the main `for(;;)` (24593): `try_next_line` (24657), `decode_turn` (24662), `adm_run` (24650/24854), `refus... | the line, the slot state, the dispatch | int-14e:13,int-14d:8,p5-ranks:5,rocm-pressure-swap:4 |
| R77 | 25247-26269 | 1023 | 25 | 4 | conv/ + model/ | `put` (25386), `upload_mrope` (25450), `starts_with` (25566), `yarn_skip` (25661), `tokens_match` (25743), ... | the solo state, mrope, the token match, the incoming conversation | int-14e:6,rocm-pressure-swap:4,p3-vision-loan-engine:4,p3-step-overhead:4 |
| R78 | 26270-26835 | 566 | 13 | 7 | sched/ (ReadPipeline/pregrow) | `off_path` (26409), `windows_ok` (26647), `read_windows_pl` (26684), `fail` (26710), `think_before` (26778)... | the windows, the pregrow | - |
| R79 | 26836-27588 | 753 | 13 | 11 | sched/ + mem/ | `run` (26975), `run1` (27064), `give_way` (27080), `env_on` (27137), `piece_now` (27475), `piped_decode` (2... | the solo run, the give-way | int-14e:13,root-ckpt-batch:11,rocm-pressure-swap:2,p3-vision-loan-engine:2 |
| R80 | 27589-27782 | 194 | 5 | 3 | conv/ + model/ | `pin_checkpoint` (27728), `solo_yarn_rows` (27754), `yarn_cross` (27765), `ctx` (27817), `merge_from` (2785... | the checkpoint pin, the yarn rows | - |
| R81 | 27783-28202 | 420 | 10 | 2 | conv/ | `dev_of` (27922), `zero_slot` (27923), `hash_slot` (27937), `mix/mixv/mixb` (27939-27941), `snap_slot` (279... | the snapshot hash/diff | - |
| R82 | 28203-29630 | 1428 | 16 | 7 | conv/ + mem/ | `dec_snap` (28342), `pf` (28775), `msd` (28796), `hash_dev` (28995), `hash_cells` (29009), `kv_arrays` (290... | the decoded snapshot, the KV arrays | int-14e:6,int-14d:6,p5-ranks:3,rocm-pressure-swap:2 |
| R83 | 29631-30154 | 524 | 16 | 0 | conv/ | `on_disk` (29770), `delta_ok` (29774), `to_write` (29777) | the on-disk delta | - |
| R84 | 30155-31271 | 1117 | 39 | 17 | app/ + experts/ + spec/ + gpu/ | `read_ids` (30294), `apply_pending` (30456), `adapt` (30489), `draft_next` (30753), `pf` (30790/30812), the... | the pending swaps, the drafter, the device buffers | - |


## 5. The collision landscape

Method. For each of the 32 branches (scratch/p4/scan_list.txt): `git merge-tree --write-tree HEAD <tip>`;
CONFLICT when the tree lists generate.cpp; otherwise `diff --unified=0` against HEAD's file gives the branch's
edits as HEAD-coordinate spans. Pure insertions span (A-1, A) - they straddle the boundary conservatively. The
active set = the q1- branches (local and remote) with unmerged direct generate.cpp commits in the 1.4 line.
129 such commits exist across all q1- branches; a 36-branch representative union covers 96 of them
(scratch/p4/coverage_check.py); the 33 uncovered are held only by saguaro/q1-pr23-review - the 1.3.x line,
outside the active set (its non-ancestral five: int-1312a, hip-batch-fault-grow, check-longctx-one-token,
port-lookup-drafter-skip, mac-arena-pressure; the 1.3.11-line ones - rel-1311-final, int-1311d,
grow-or-wait-1311, metal-ctx-check-1311, mac-slotgive - are already ancestors of int-14e).

| branch | tip | unmerged | merge |
|---|---|---|---|
| p3-grow-path | f92329d0b3 | 24 | CLEAN |
| p3-foreign-pressure | a1c4f6aec3 | 19 | CLEAN |
| p3-force | bc7aaa6cbb | 19 | CLEAN |
| p3-memory-modes | 4a0f1ec953 | 20 | CLEAN |
| p3-vision-loan-engine | ad7bffa0b9 | 17 | CLEAN |
| p3-pregrow-wiring | c29c8d78ba | 19 | CLEAN |
| p3-evict-experts | fa117e37a4 | 4 | CLEAN |
| p3-evict-conversations | 49eee60cd6 | 4 | CLEAN |
| p3-conv-owned-kv | c834faa200 | 5 | CLEAN |
| p3-plan-at-load | 5e9f75b839 | 6 | CLEAN |
| p3-host-arena | b8950f701a | 4 | CLEAN |
| p3-mem-thread-pregrow | be862213df | 17 | CLEAN |
| p3-pause-engine | 5b194aeeb2 | 17 | CLEAN |
| p3-step-overhead | da89287527 | 15 | CLEAN |
| p3-setup-validity | c8ec35fb38 | 3 | CLEAN |
| p3-evict-ple-pagecache | 594aad00ad | 3 | CLEAN |
| p3-engine-settings | d7f7635910 | 1 | CLEAN |
| p3-delete-solo-session | 16db01c3af | 37 | CLEAN |
| p3-delete-engine-refusals | 8470d670e5 | 38 | CLEAN |
| layer-pause-reuse-zero | e039c6ad99 | 38 | CLEAN |
| rocm-pressure-swap | 061a39bf32 | 38 | CLEAN |
| int-14d | dc22ce06f7 | 44 | CLEAN |
| int-14e | dba2641544 | 82 | CONFLICT |
| p5-conv-identity | ecec473d36 | 1 | CLEAN |
| p5-ranks | c839a832e6 | 1 | CONFLICT |
| p6-exact-verify | 9432360618 | 1 | CLEAN |
| root-ckpt-batch | 0f016a464a | 12 | CONFLICT |
| prefill-pipe-explore | 988e281b02 | 13 | CONFLICT |
| prefill-pipe-stale | b2f9803186 | 13 | CONFLICT |
| qwen4-ep-build | 8536cb8ede | 8 | CLEAN |
| port-spec-pipe | 1282527da1 | 4 | CONFLICT |
| p3-conformance-review | 0fa4aa5b58 | 37 | CLEAN |

Six branches conflict on generate.cpp: int-14e (82 unmerged commits, 181 hunks, 33,428 merged lines - the
integrator; its heaviest regions: R75:124, R57:74, R40:25, R73:23, R69:22, R60:19), root-ckpt-batch (60
hunks), prefill-pipe-explore/stale (37 each), port-spec-pipe (26), p5-ranks (14 - one commit, but on a hot
line). The other 26 auto-merge.

Tip-drift robustness. Two tips advanced between the first scan and this report (int-14e
d92636d216->dba2641544; p3-delete-engine-refusals f626a2d1f6->8470d670e5 - unit-7 warned tips move during the
work). Both were re-simulated at their current tips; the region collision table is byte-identical (diff = 0
lines). The conclusions are robust to this drift - and unit-7's lesson stands: re-verify at merge time.

Heavy zones (do not move now): R01/R85/R10/R26/R27/R28 - the includes, the `Options` struct, `usage`, the main
preamble and the flag resolution are edited by 18-29 branches each (every feature branch adds a flag, a field,
a usage line); R48 (four branches at 59 lines), R54 (four at 179), R56 (four at 132), R57 (int-14e:74,
grow-path:65), R75 (int-14e:124, rocm:114, delete-solo:112, engine-refusals:112), R40 (eleven branches;
int-14e:25, rocm:23, foreign-pressure:23, delete-solo:23), R69/R73 (int-14e:22/23, root-ckpt-batch:16/21),
R74/R76/R77/R79 (int-14e + delete-solo + rocm). These are the first map's Wave-4 surfaces and the P3 jobs'
territory; they stay until those jobs land.

Clean zones (zero across all 32): R02, R03, R06, R07, R08, R09, R13, R16, R17, R18, R19, R20, R21, R22, R23,
R24, R25, R30, R31 (remainder), R34, R35, R36, R38 (remainder), R41, R42, R43, R44, R45, R46, R49, R58, R63
(remainder), R64, R68, R78, R80, R81, R83, R84, R87, R88, R89, R90, R91 - 44 regions.

## 6. The survey (what was struck, and why - every candidate read before the choice; line numbers current)

| candidate | struck because |
|---|---|
| R31 remainders (slot_drop, bslot_ss@6928, the carve loop, the env IIFEs) | unit-7's strikes hold: slot_drop is device (OnDevice + cudaFree/munmap); the env IIFEs (batch_slot_reclaim, regroup_on) have no captures - moving them would move an env read (the env-ban surface) and they are config/'s (P6's); bslot_ss feeds R81's hash_slot, which device_syncs (the barrier chain below) |
| R38 remainders (init_prompt_paths@11782, own_fits@11822) | device: sp.init over a stream, cudaMemGetInfo, the OnDevice guard (unit-4's strike; re-verified - R38 dev=32) |
| R61 remainders (regroup@19341, landed, group_active, end_slots_vram) | collisions are now light (port-spec-pipe:2, int-14e:2) but device via stage_verifier(k).batch_launch_ready + the BSlot barrier (unit-7's strike holds) |
| R52 plan_round/learn_round | the BSlot barrier (bs[] is vector<BSlot>; BSlot@16470 is main's) + ver.batch_captures() device (unit-7). The bdone_stats telemetry half carries light collisions (int-14e:3, p5-ranks:2, int-14d:2, port-spec-pipe:1) - behind the obs/ core below |
| R34/R48/R60/R88 (sample/) | device (dev 38/23/13/5) + R48 heavy (four branches at 59) + R60 (port-spec-pipe:22, int-14e:19). R34/R88 are collision-free but device - GPU-owed units, not now (unit-7: sample/ exhausted of device-free slices) |
| R62 pump/pipe_drain | pump: device + collision (int-14e:15, port-spec-pipe:13); pipe_drain: the BatchStallWatch barrier - resolved by unit 9 below - plus device |
| R63 add_main_streams@19789 | the ConvStreams barrier - resolved by unit 10 below - plus device |
| R81 the snapshot hash/diff (27783-28202) | collision-free, but hash_slot@27798 reads bslot_ss[k][b] + OnDevice + device_sync() - barrier + device (the bslot_ss chain above) |
| R83 the on-disk delta (29631-30154) | collision-free, but on_disk/delta_ok/to_write consume TurnHold@13249 - R42's type; moves after R42's state half (M7 order) |
| R45/R46/R89/R33/R37/R39/R23/R25/R87 | collision-free or light but device-dominant (dev 54/44/31/93/40/93/28/29/25): GPU-owed units for later waves; R89 also carries 15 env reads + the threaded parallel load |
| R40 (12560-12959) | eleven-branch collision (int-14e:25, rocm:23, foreign-pressure:23, delete-solo:23, +7): struck now |
| R32/R70/R76/R77/R79/R80 - the solo path + refusal texts | M20's deletion: p3-delete-solo-session (37 unmerged) + p3-delete-engine-refusals (38) are active on exactly that deletion (unit-7's strike holds; delete-solo hits R32/R40/R47/R48/R50/R51/R54/R56/R62/R69/R73-R77/R79/R82) |
| R36/R49/R54/R55/R56/R57/R75/R78 | the first map's Wave-4 deferrals (M14/M15/M16/M18/M19 - the grow-path, foreign-pressure, vision-loan gates). R36/R49/R78 scan collision-free at current tips, but the deferrals are honored: the P3 jobs are active and tips move (section 5). R54/R55/R56/R57/R75 are also collision-heavy |
| R47/R67/R72/R73/R74 (serve/, M6) | R47: eight branches (rocm:4, vision-loan:4, delete-solo:4, engine-refusals:4, +4 more); R67/R72: light but real (int-14e/p5-ranks/p5-conv-identity); R73/R74: int-14e:23/10 + root-ckpt-batch:21. M6 waits for the line-protocol-surface branches; p3-line-protocol itself is merged (section 1) |
| R05/R85/R10/R27/R28 (config/, M1 + the app preamble) | the collision magnets: Options/usage/flag-resolution carry 18-29 branches each (1-8 lines apiece). M1 is effectively blocked until those land; only R09 (1104-1154) + R13 (1495-1514) are clean - 71 lines of micro-leaves, available to any wave-1 unit |
| R84 teardown (30155-31271) | collision-free but dev=39, env=17, and Wave-5 residue (M21 - last, per the first map) |
| R14/R15/R16/R23/R65/R86/R87 (exec/, M12 beyond R30) | qwen4-ep-build:8 (R14/R15), :1 (R65/R86); device-dominant (R23:28, R25:29, R87:25); R16 is clean (147 lines, dev=2). M12 follows unit 13 |

## 7. The next six units, ranked (lowest-collision first)

All six are collision-free across all 32 active branches at current tips; within that they rank by device
dependence, then barrier value, then size. House conventions: one unit per commit; moves separate from changes;
state structs hold main()'s locals by reference (the unit-5/6/7 pattern); namespaces follow the tree's
(strata::sched/group_policy, strata::spec/draft_glue, strata::turbo/registry - so strata::platform, strata::obs,
strata::conv, strata::model, strata::mem, strata::exec).

**Unit 8 - platform/ (M2's remainders): R18 + R19, current 1856-2081 (226 lines).**
Contents: ram_note/MemSample/mem_sample (the host-memory telemetry) + file_tier_activity/disk_wait_thread_count/
stage_text/on_rotational_disk/disk_wait_threads/drive_read_gbps/launch_blocking (the disk/IO probes).
State struct: none - every item is a free function or static in the anon ns; the unit is a header + namespace,
no captures to carry. Device: host-only - the 3 "dev" lines are comments plus the CUDA_LAUNCH_BLOCKING env name,
and launch_blocking only getenvs (no CUDA call). The 2 env reads (SAGUARO_SSD_GBPS in drive_read_gbps,
CUDA_LAUNCH_BLOCKING in launch_blocking) move with the probes - platform/ owns them, and no active branch reads
either (R19 collision = zero). Unlocks: nothing blocked; it completes wave 1's leaves beside units 1-2. Call
sites stay (mem_sample/ram_note in the serve VRAM beat + the RAM guard; launch_blocking in load/verify;
drive_read_gbps in telemetry). GPU owed: none. Rank 1 - the lowest-risk region pair in the file.

**Unit 9 - obs/ (M3's core): R08 + R21's obs half, current 562-672 + 2087-2144 + 2164-2210 (~230 lines).**
Contents: the BatchStallWatch (562) / BatchStallPhase (593) / SwapHome (619) types + stall_report (2087) +
adapt_nowait/adapt_lag/adapt_overlap/adapt_evict_sync (2164-2210).
State struct: the types are self-contained - BatchStallWatch { Clock::time_point, armed/said bools, a
std::function decoding the caller sets }; BatchStallPhase { the static SAGUARO_PIPELINE_DEBUG env, a scope
guard }; SwapHome { int dev; an ExpertCache* (a core type) }. stall_report(std::FILE*, uint64_t) is pure;
adapt_* are pure env-static readers.
Left in place (device, listed): mem_mark@2145 (cudaMemGetInfo - obs/ later behind an injectable reader, or it
stays) and res_check/res_patch_pairs/res_pairs_alloc@2211-2265 (the cudaMemcpy read-back - experts/ later,
GPU-owed). Unlocks: R62 pipe_drain - unit-7's strike was exactly "BatchStallWatch/BatchStallPhase are
generate.cpp's anonymous-namespace types - not visible from sched/". This move makes them visible. GPU owed:
none. Rank 2 - collision-free, host-only, barrier-removing.

**Unit 10 - conv/ (M7's first slice): R22, current 2266-2493 (228 lines).**
Contents: JobThread (2266), fnv1a (2359), conv_state_sizes (2367), ConvStreams (2378), ConvSyncScope (2392),
checkpoint_save (2411), checkpoint_restore (2429), ConvCheckpoint, CheckpointPool (2451).
State struct: the type bundle - ConvStreams { vector<pair<int,cudaStream_t>>, vector<pair<int,cudaEvent_t>>,
static run() delegating to conversation_detail::narrow_sync }; ConvSyncScope a function-pointer table (host);
checkpoint_save/restore delegate to strata::core::conversation_checkpoint_save/restore (the library);
JobThread/CheckpointPool are host thread pools.
This is the barrier-removal unit unit-7 named: "the manager's decision on a barrier-bound slice (e.g. moving
BSlot/ConvStreams first, the map's M7)". ConvStreams/ConvSyncScope/ConvCheckpoint are what R63
add_main_streams, R42 and R73 consume. GPU owed: card-build verification only (CUDA-typed headers behind the
engine's existing compat guards; no behavior change - the manager's build, CB1). Rank 3 - collision-free,
mechanical, unblocks two downstream strikes.

**Unit 11 - model/ (M11's leaf): R24, current 2568-2651 (84 lines).**
Contents: load_control_vectors - a free function (Options&, ModelGeometry&, string& summary, uint64& digest,
string& err). State struct: none. dev=0: pure host GGUF file reads. Optional companion (not required): R68's
stage_prefill seam (20806-20838, 33 lines, cudaStream_t-typed - the barrier to R73, but R73 is
collision-blocked anyway; deferred with GPU owed). Rank 4 - perfectly clean but small.

**Unit 12 - mem/ (M14's now-eligible core): R35 the chunk plan, current 10371-10712 (342 lines).**
Contents: slots_from_bytes, bytes_from_slots, lend_slots, request_chunk, equal_chunk, planned_chunk,
biggest_chunk, plan_lend, old_rule, room_of, scan, host_plan_chunk, add.
State struct: ChunkPlanState { strata::core::ExpertCache& xcache (R33@8503 - stays in main until M13),
const int64_t& kAutoLendPct }. The kAutoLendPct definition@10442 stays in main: R37 (@11057/11483/11515/11621),
R49 (@16341) and R82 (@29740) consume it - and it is NOT R30's separate region-local@6110 (same formula, two
definitions; section 10 Q2). host_plan_chunk takes its chunk parameters by value; request_chunk is pure.
The 7 env reads move with the plan (SAGUARO_QFN_EVEN_CHUNKS, SAGUARO_PREFILL_EQUAL, SAGUARO_PREFILL_LEND_PCT,
SAGUARO_SPLIT_CHUNK16K, SAGUARO_GFX12_CHUNK, SAGUARO_PREFILL_HOST_PLAN, SAGUARO_PREFILL_PLAN_TOKS) - no active
branch touches R35 or these envs (p3-engine-settings' single commit hits R85/R10 only). The first map's M14
defers R36 (kvg backing), R49 (vision loan) and R54 (give-way) to Wave 4 - R35 is not deferred. dev=2
(comments). GPU owed: none. Rank 5 - collision-free; the xcache reference is the unit-5/7 pattern (a state
struct holding an out-of-unit reference is how PromptPoolState/DecodeTurnState already work).

**Unit 13 - exec/ (M12): R30 the split search, current 5951-6578 (628 lines).**
Contents: the whole search - gdn_snapshot_bytes, carve_bytes, stage_room, stage_left, cost, predict, stage_max,
chunk_bytes, can_start, slots_est_of, fit_one, all_fit, room_mib, parts_of, consider, proportional, search,
range_hold, fmt, split_diagnosis, stage_of. All 25 lambdas are defined AND called inside the region (search
@6330, called @6431/6459/6476) - self-contained; PartStat@6219 and kAutoLendPct@6110 are region-local.
State struct: SplitSearchState { Options& o, const std::vector<GpuStage*>& stages, the native_pack/lay
references, ... }.
The caveats - why it ranks sixth despite zero collisions: (a) stage_room@5995 calls cudaMemGetInfo (a live VRAM
read) - GPU owed: the on-card split-plan identity after the move; the first map called M12's split search "pure
planning - G0", but that read keeps this one G1 (placement changes behavior); (b) the stages[i-1]->dev reads
are the GpuStage barrier - one int field, but the GpuStage type (R17@1832-1855) is unmoved, and the first map's
4.2 says it "must split" across model/+experts/+exec (section 10 Q1). The 10 env reads (the split knobs) move
with the region. Rank 6.

Successors (not in the six): R41 session identity (12960-13174, 215 lines, collision-free, dev=2; ckpt_use's
mutable counters w_park/w_park_bytes/hour_at -> a CheckpointCounters state) is M7's second slice right after
unit 10 (it consumes ConvCheckpoint). The micro-leaves R09+R13 (71 lines) and R02+R03+R07 (74 lines) are
collision-free and available to any wave-1 unit. R89/R46 (experts/, collision-free but dev 31/44) are the
GPU-owed units after these.

## 8. Tests run and their results

- `tools/gen_region_map.py` (extracted to scratch/p4/) `--file engines/qfn/src/program/generate.cpp --check`:
  rc=1 with exactly the 5 expected MISSING anchors (section 3); `--json`/`--txt` written to
  scratch/p4/regionmap_current.{json,txt}. Its unit test (scratch/p4/test_gen_region_map.py): 23 tests OK,
  4 skipped, rc=0.
- scratch/p4/region_report.py + final_table.py: rc=0; outputs scratch/p4/region_table2.md / final_table.md;
  the shift model verified at the 12 anchors listed in section 3.
- Merge simulations: 32 branches via scratch/p4/hunk_scan.sh (git merge-tree --write-tree): 26 CLEAN / 6
  CONFLICT (section 5's table); the two moved tips re-simulated individually at their current tips - the
  collision table identical (diff = 0 lines).
- Branch scan: 1228 q1- branches (local+remote); 129 unmerged direct generate.cpp commits; coverage_check.py:
  96 covered by the 36-branch representative union, the 33 uncovered held only by saguaro/q1-pr23-review
  (1.3.x line, outside the active set).
- p3-line-protocol: rev-list count 0 (merged; section 1).
- No engine build, no GPU binary, no engine run, no nvidia-smi (CPU-only per the plan; an analysis-only job has
  nothing else to run).

## 9. GPU work left to the manager (listed, not run)

- Unit 10: the card-build verification of the conv/ headers (ConvStreams/ConvSyncScope CUDA types behind the
  compat guards) - the engine build is the manager's (CB1).
- Unit 13: the on-card split-plan identity after R30's move - stage_room's cudaMemGetInfo read decides
  placement, so the move is G1, and the plan must come out identical on the card.
- Future units carrying device debt (not ranked now): R34/R45/R46/R33/R37/R39/R84/R23/R25/R87 (dev 16-93);
  R21's mem_mark + res_* (cudaMemGetInfo/cudaMemcpy); R62/R63/R81 (device_sync/OnDevice).
- The six CONFLICT branches need the manager's merge decisions when their jobs land (int-14e is the largest:
  82 unmerged commits, 181 hunks).

## 10. Open questions

1. R17 `GpuStage` (1832-1855, 24 lines, collision-free): move the type wholesale now - which unblocks unit 13
   and others - or wait for the first map 4.2's split decision ("must split" across model/+experts/+exec)?
   Unit 13's state struct assumes the type is available via a header; if the split is preferred, unit 13 waits.
2. kAutoLendPct has two definitions: R30's region-local@6110 (moves with unit 13) and R35's@10442 (must stay
   in main until R37/R49/R82 move - ChunkPlanState holds a reference). Should the mem/ unit eventually own the
   @10442 definition once M13/M18 land, or does it stay a main()-level constant forever?
3. R35's 7 env reads move with the plan (unit 12). If P6 (p3-engine-settings) intends env ownership, coordinate
   before unit 12 - currently zero contact (its single unmerged commit hits R85/R10).
4. Wave-4 deferrals honored despite clean scans: R36/R49/R78 are collision-free at current tips, but the first
   map defers them behind the active P3 jobs (grow-path 24 unmerged, delete-solo 37, engine-refusals 38,
   foreign-pressure 19, vision-loan 17, rocm 38). Re-score when any lands - tips move (section 5's lesson).
5. R41 (M7's second slice) is sequenced as unit 10's successor, not folded into the six - the plan asked for
   4-6 units; six are named. The manager's call whether R41 rides unit 10's commit or stands alone.
6. The 1.3.x residue (33 commits, held only by saguaro/q1-pr23-review): outside the active set. If that line
   revives, re-run the scan (coverage_check.py + hunk_scan.sh are in scratch/p4/).
7. The first-map branch (saguaro/q1-p4-split-map) is still not in this history; docs/dev/ does not exist in
   this worktree. This report + the first map's copies (scratch/) are the record until a branch merges one.

## 11. Rules checked / constraints honoured

- CPU-only: no GPU binary, no engine run, no nvidia-smi. Unattended: no questions asked.
- Stayed in the worktree: every artifact is under scratch/ or is this report. One deviation, disclosed: a
  5-line throwaway file (/tmp/t.txt) was written while confirming diff's pure-insertion header convention -
  outside the worktree, nothing in the repo depends on it, and the removal itself was blocked by the
  sandbox's external-directory rule, so it remains in /tmp.
- No `git stash`, no `pkill -f`/`pgrep -f`, no sub-agents, no push. Relative paths only; no `cd`.
- Named paths only for `git add` (this report, force-added per the house pattern - the shared exclude names
  it); never `git add -A`. No attribution lines; plain commit message.
- serve/qfn_engine.py untouched (no code was edited at all). The plan names no test modules (analysis-only);
  the house tool's own unit test was run alone.
- Single commit: the plan has no numbered steps; the deliverable is one file.