# REPORT-plan-kv-prefix-share.md

DESIGN ONLY, NO CODE (plan: "Base: saguaro/q1-int-1310a. DESIGN PLAN ONLY, NO CODE."). This run
wrote this report and nothing else. Base: this worktree's HEAD `bb4060d8ad` (branch
`saguaro/q1-plan-kv-prefix-share`, off `saguaro/q1-int-1310a`; VERSION 1.3.10-beta.1).

SCOPE carried out: only the FIRST item of PLAN-plan-kv-prefix-share.md - the basalt #2511 + #2553
excerpt (the lines after it in the source report belong to other items and are context only).

Source excerpt: REPORT-up-sweep-1213b.md lines 358-365 ("#2511 share immutable physical KV prefix
pages copy-on-write across slots + #2553 share session prefixes across concurrent requests - the
multi-chat axis for the plan's 1-2-chats goal ... no cross-slot page sharing"). The cited report
lives outside this worktree (`/data/llm/saguaro-q1-up-sweep-1213b/`), so per the run rules it was
recovered from THIS repo's git history instead: commit `71f05ad696` carries it; recovered to
`scratch/REPORT-up-sweep-1213b.md` (658 lines, uncommitted - scratch/ is gitignored, .gitignore:22)
and the cited excerpt read there (lines 358-365, verified identical to the plan's quote). This is
the same recovery the 1213/1214 surveys used for their out-of-tree inputs.

Upstream code read (plan: "read the upstream PR code (gh api / git fetch of the upstream repo)"):
both PRs fetched 2026-12-14 via `gh api` (authenticated, public reads) into `scratch/kv-prefix/`:

- **jesdga95/basalt #2511** "core, qwen4exp: share immutable physical KV prefix pages copy-on-write
  across slots" - OPEN, head `core/cow-shared-kv-prefix` @ `007d95dd4c` (body's measured candidate
  `d263d1fc9`), 23 files, +1020/-97. Body + full diff read (`pr2511-body.md`, `pr2511.diff`).
- **jesdga95/basalt #2553** "serve, core: share session prefixes across concurrent requests" -
  OPEN, head `fix/session-prefix-sharing` @ `7e41124cb1` (body's measured candidate `3972ec3ec`),
  108 files, +5338/-279. Body + full diff read (`pr2553-body.md`, `pr2553.diff`).

Our matching code read (plan: "QFN is the reference engine"): `engines/qfn/src/program/generate.cpp`
(30,952 lines), `serve/qfn_engine.py` (4,659 lines), plus the headers/sources the design touches -
every file:line below verified at this HEAD by reading it.

## 1. What upstream does

### 1.1 Basalt #2511 - physical KV prefix pages, copy-on-write, across batch slots

The problem: with N concurrent batch slots sharing a long system prompt / conversation prefix,
`Engine::slot_copy_cells` backed a FULL private copy of the prefix in each slot's `KvArena` and
device-copied every byte. Measured (their RTX box, Qwen4-35B-A3B, `--kv int8`, 16K shared prefix,
4 slots): the 3 copied slots backed +248 MiB of KV each (+916 MiB total), duplicating 178 MiB/slot
of identical immutable prefix pages.

The mechanism, in three layers:

1. **`core::vmm`** (`include/basalt/core/vmm.hpp`, `src/core/vmm.cpp`): three new primitives on the
   existing CUDA-VMM wrapper - `map_only` (map a handle's granules into a range WITHOUT setting
   device access), `map_handle(..., read_only)` (map + `CU_MEM_ACCESS_FLAGS_PROT_READ`), and
   `set_access(va, bytes, read_only)` (flip an already-mapped range between RO and RW, batched).
2. **`core::ElasticArray`** (`include/basalt/core/elastic_array.hpp`, `src/core/elastic_array.cpp`):
   the per-extent raw handle becomes a refcounted `std::shared_ptr<Page>` (the `KvReservoir`
   ownership rides the Page's destructor - the physical granule is given back to the reservoir only
   when the LAST mapping of it is gone), plus:
   - `share_prefix_from(src, prefix_bytes)`: multi-maps `src`'s COMPLETE granules strictly inside
     `[0, prefix_bytes)` read-only at the SAME virtual offsets in this array - zero new physical
     VRAM, zero copy. Guards: same device, same granularity, not plain, device idle; the destination
     is mapped first and the source flipped read-only LAST, so a partial failure rolls the
     destination back without leaving the source stuck RO. Batched `set_access` once per contiguous
     range.
   - `privatize_from(offset, ...)`: the software CoW. For every backed extent overlapping
     `[offset, backed)`: sole-owner granules (`use_count() == 1`) flip back to RW in place (batched);
     still-shared granules (`use_count() > 1`) get a FRESH private page - the full granule is copied
     through a scratch VMM mapping (so live cells in a boundary-straddling page survive) and the VA
     is remapped to it. No-op when `offset >= read_only_end()` (the O(1) fast path: a decode past
     the shared prefix never synchronizes).
   - O(1) accounting: `read_only_end()`, `shared_bytes()`, `unique_bytes(seen)` (dedup by handle),
     `shared_prefix_with(other, max_bytes)`.
3. **The engine wiring** (`src/models/qwen4exp/...`, `src/program/serve/...`):
   - `Engine::privatize_slot(b, pos)` guards EVERY mutation path (`slot_read`,
     `slot_running_restored`, `slot_restore_cells`, `slot_restore_cells_read`, `zero_slot`,
     `slot_copy_cells`, `solo_decode`, `vis_set`): drain the slot's in-flight windows, then
     `privatize_from(pos)`; `drop_shared_slot(b)` unmaps shared granules to 0 before a pos-0
     overwrite (so resetting a shared slot never allocates duplicate private pages).
   - `slot_copy_cells` shares the complete immutable prefix granules below `positions` read-only
     before backing only the unshared tail; `conversation_kv_copy` skips already-shared prefix pages
     (copies only a partial boundary page and the tail).
   - VRAM accounting deduplicates shared handles (`tracked_kv_vram`, `slot_kv_by_card`), and slot
     growth doubles only the PRIVATE tail beyond `session_kv_shared_cells`.
   - `Request::prepare_prompt` DEFERS `admit_room()` for an empty idle batch slot (on models with
     `slots_copy_checkpoints()`) until `restore()` knows whether a live slot prefix will be copied -
     so the share maps first and no temporary private-VRAM spike + unmap/remap cycle happens.

Measured (their ABBA, 150 W, 4-slot 16K shared-prefix + 8K mid-prefix boundary COW rewind + pos-0
reset, with and without `--kv-pool 32768`): 3-copy VRAM delta **+916 -> +382 MiB (534 MiB saved,
178 MiB/slot)**; per-slot elastic KV backing +248 -> +70 MiB in ~1.0 ms; admission latency
+1.4 ms/slot (the share, not a copy); single-slot decode 349.2 -> 349.8 tok/s (+0.16%, no
regression); **bitwise-identical** greedy tokens and logprobs (`max |d_logprob| = 0`, 224 tokens
across rewind + reset + multi-turn continuations). Their tests: a GPU `elastic_array_test` (multi-slot
sharing, refcount survival after source release, sole-owner RW flip, mid-granule boundary COW byte
preservation, `unique_bytes` dedup, reservoir recycling), a new `kv_arena_cow_test`, CPU ctest 10/10,
`batch_identity.py --slots 2,4` BATCH IDENTICAL. Explicitly NOT in the PR: models other than
qwen4exp, drafter-ring sharing, deferred admission for non-empty cached slots.

### 1.2 Basalt #2553 - session prefixes shared across CONCURRENT requests

The problem (their issue #1153): when several cold requests with an identical long prefix arrive
together, the cache consumed a matching RAM image on the FIRST restore, most session adapters could
not copy positional cells, and the cold siblings entered prefill BEFORE any source was ready - so
every sibling re-read the whole prompt. Fixing one path left redundant full prompt reads in the
others.

The mechanism, two halves:

1. **Serve-side coalescing** (`serve/engine/process_prefix.py` new, `process.py`,
   `process_batch.py`, `process_lines.py`, `process_slots.py`; engine side `src/program/serve/
   shared_prompt.cpp`, `prompt_handles.cpp`, `prompt_parts.hpp`, `request*.cpp`, `protocol.cpp`,
   `session_*.cpp`): an input-thread prefix-match protocol - `PHEAD <handle> <candidates>` (the
   engine answers how much of each candidate's held prompt this prompt shares), `PFREE <handle>`
   (bounded prompt-handle ownership; cap `64 + 4 * batch`), `INFO prefix_min=N` at load. Long cold
   requests with an exact common prefix elect ONE pending leader; compatible followers wait WITHOUT
   occupying a slot or the control/admission queues, then rematch the published checkpoint. The
   match key (`prefix_key`) excludes state-changing sampling keys and hashes immutable media bytes.
   `Runtime::shared_prompt_cuts` emits exact shared-prefix checkpoint cuts ONLY at boundaries shared
   with other currently-held prompts - a lone sequential request stays unsplit, so ordinary prompt
   chunking is unchanged. `ConversationCache::keep_after_restore` lets parallel receivers all
   continue the same deepest checkpoint/live image (a lone receiver keeps the old exchange), and
   `put_back` stops a returned loan from resurrecting a superseded turn.
2. **Checked positional-cell copying** (`include/basalt/core/cell_copy.hpp` +
   `cell_copy_layout.hpp` new; `src/core/checkpoint_transfer.cpp`; the six session adapters -
   deepseek41, ernie55, gemma4, glm5next, hy4flash, inkling2 - `session_state.cpp` /
   `session_decode.cpp` / `session_prompt.cpp` each): `CellCopyPlan` validates layouts (no
   overlapping rows), drains BOTH owners' streams, copies device-local regions (`cudaMemcpyAsync` /
   `cudaMemcpy2DAsync` by pitch), and completes queued work before returning; failed direct copies
   fall to the enabled RAM tier. Existing running checkpoints supply the recurrent, sliding-window,
   position, indexer and drafter state. No arithmetic kernel changed; no new flag or env knob.

Measured (their RTX 5090 Laptop 24 GB, Qwen4-35B-A3B, 6-slot 30K divergent cold burst ABBA -
29,501-token shared head + 6 distinct tails): wall **22.51/13.44/13.17/22.22 s (1.68x end-to-end)**;
the engine logs show the baseline ran 6 FULL reads (TTFT 2.5-12.8 s) while the candidate ran 1
leader read + 5 follower copies (TTFT 3.6 s). Parity: `--diag-batch-check` 704 windows 0 differ,
session-copy check 10 copies / 320 rows `max |d_logprob|=0`, greedy/batch IDENTICAL at 2/3/6 slots,
paired quality suite KLD A-B = 0.000000. Tests: CPU ctest 160/160 (incl. `serving_session_test`
596 checks), new `test_prefix_coalescing.py` / `test_prefix_restart.py` /
`test_parallel_restart.py` / `test_cache_clear.py` (61 passed), `serving_prompt_protocol_test.py`,
GPU `session_prefix_gpu.py` (stages 1-6 + cold-six exact, 1 full read). NOT in the PR: physical KV
page sharing (that is #2511), multi-slot enablement for single-slot adapters, cache-capacity
increases.

### 1.3 How the two compose (the #9729 §2.3 question)

#2511 is the VRAM + admission-copy axis: N conversations sharing a prefix HOLD the prefix KV pages
once (CoW on divergence). #2553 is the cold-read axis: N concurrent requests sharing a prefix READ
it once (one leader, followers rematch). They compose: coalescing produces the published checkpoint,
page sharing holds its KV once across the slots that continue from it. The up-sweep's note stands -
page-level sharing beats re-reading the prefix EVEN WHEN the checkpoint exists (a checkpoint reuse
still copies the prefix KV into the new session's arena and still holds N physical copies); and the
two together also beat a checkpoint that does not exist yet (the cold burst).

## 2. What we already have (file:line, all verified at this HEAD)

The machinery below is why the design in §3 is an integration, not a new subsystem.

**VMM (the physical-page layer #2511 builds on) - present, CUDA + HIP, RW-only, 1:1:**
- `engines/qfn/include/strata/core/vmm.hpp:49-94` - `VmmRange`: an address range reserved once,
  physical chunks mapped/unmapped in granularity-sized pieces; `h_` is a per-chunk handle vector
  (0 = unmapped), `map_range(lo, hi, take)` maps chunks from a take-or-create loop, `unmap(i)`
  hands the chunk back. Chunk handles are `VmmChunk` (unsigned long long), owned 1:1 by the range.
- `engines/qfn/src/core/vmm.cpp:91-121` - per-device availability: resolves the driver entry points
  at runtime (`cudaGetDriverEntryPoint`, no libcuda link) and checks
  `CU_DEVICE_ATTRIBUTE_VIRTUAL_MEMORY_MANAGEMENT_SUPPORTED` + the granularity; `vmm_reason()`
  (:132-138) is the load's one line saying ENGAGED or the fallback reason. `set_access`
  (:217-227) is hardcoded `CU_MEM_ACCESS_FLAGS_PROT_READWRITE` - no read-only mapping exists yet.
- HIP branch `vmm.cpp:259-439`: `hipMemAddressReserve/hipMemCreate/hipMemMap/hipMemSetAccess`
  (ROCm 6+, `SAGUARO_HIP_VMM=0` turns it off); `set_access` (:398-410) is RW-only too; the
  RX 9070 XT translation-flush quirk is handled (`flush_translations`, :412-427 - a map without the
  flush faulted shaders on ROCm 7.1). No VMM at all for Metal / gfx906 / ROCm < 6
  (`vmm.cpp:443-457` stub: "this build has no virtual memory").
- Consumers today: the elastic K/V (`--kv-grow`, `SAGUARO_KV_VRAM_ELASTIC` on -
  `docs/SETTINGS.md:2370`), the elastic --batch slot sessions (`SAGUARO_ELASTIC_SLOTS`,
  `docs/SETTINGS.md:2362`, default off but live in the T4 configs - `docs/DIVERGENCE.md:531-537`),
  the resident-window elastic (`SAGUARO_KV_RESIDENT_ELASTIC`, `docs/SETTINGS.md:2372`), the expert
  cache's own arena, the GLM engine's elastic contexts (`docs/SETTINGS.md:149` - and the P40 box's
  community run used its `_KV_GB` knob, `docs/BENCHMARKS.md:40`, so CUDA VMM works on sm_61 in
  practice; the per-device check above is the authority either way).

**Per-session KV and the elastic slot sessions (the thing #2511 shares):**
- `engines/qfn/include/strata/core/layer.hpp:216-269` - `QsaState`: one QSA layer's persistent state
  per SEQUENCE - `k_pool/v_pool` (fp16) or `k_q/v_q + k_scale/v_scale` (int8, :219-224) or q4/hybrid
  (:225-232), `page_table` (:236, logical page -> physical page, -1 not resident), `kv_mode`
  (:240-244: 0 whole-in-VRAM identity table, 1 streamed host-authoritative, 2 ring), and the five
  elastic-range indices `kv_elastic / slot_elastic / host_elastic / follow_elastic / win_elastic`
  (:246-267). `slot_elastic` (:249-251) is exactly basalt's `KvArena` analogue: an elastic --batch
  slot state's arrays larger than a chunk live in a VMM range of their own, backed by
  `qsa_slots_grow`.
- `engines/qfn/include/strata/core/session.hpp:64-68` - `SessionState::slot_cells` (an elastic slot
  session's backed cells; -1 not one) and `resting` (K/V pages given back, host copy holds every
  cell); :123-136 `session_slot_fit / session_slot_rest / session_slot_need /
  session_slot_backed / session_slot_reserved` - the grow/give-back/pricing API. The give-back
  contract is the settle discipline #2511's guards need: "Only with no window touching the session
  in flight" (:124-125, :130-131).
- `engines/qfn/src/program/generate.cpp:16736-16756` - the serve loop's elastic-slot bookkeeping
  (`eslot_step`, `eslots_on`, `ehost_on`, `efit_on`), :16758-16779 `slot_mem_note` (the per-card
  backed/free MiB line - where #2511's accounting dedup lands), :18052 `slot_admit_fit`.
- The slot budget the chunks come from: the expert cache gives/takes whole chunks
  (`SAGUARO_ELASTIC_SLOTS_GIVE`; the give/take path `generate.cpp:10567-10709` - `kvg_ensure` /
  `kvg_trim`, `slot_give_guard` checked against active loans, `docs/SETTINGS.md:2364`), and
  `qsa_slot_budget` prices it (`generate.cpp:16772`).

**KV streaming (host-authoritative) - present, and a different sharing axis:**
- `engines/qfn/include/strata/kernels/kv_stream.hpp:1-27` - a streamed QSA layer keeps its
  AUTHORITATIVE K/V in pinned device-mapped host memory, identity layout; VRAM holds an `n_slots`
  page window and `page_table` becomes a RESIDENCY MAP; `kv_stream_resolve` stages misses inside
  the captured graphs; writers always write the host copy. :65-76 `KvStreamMap`. Page = 4 cells,
  4,224 B in int8 (:5) - the byte figure §5's arithmetic uses.
- `engines/qfn/include/strata/prefill/kv_prefix_keep.hpp:1-40` - the read-prefix keep
  (`SAGUARO_KV_PREFIX_KEEP`, default off): a streamed read's staging loan keeps ONE region per QSA
  layer on the card across chunks, copying only new blocks, with a watermark-block fingerprint
  guarding trust. Per-conversation today - the same fingerprint discipline a cross-slot share would
  need, in the prompt path.

**The checkpoint / prefix machinery (what we have INSTEAD of page sharing today):**
- `engines/qfn/include/strata/core/conversation_cache.hpp:27-61` - `ConversationCheckpoint`: ids,
  image keys, and the running state (gdn, ple, tails, dead, block_pos) + `rope_level`; :33-36 the
  `pin=N` shared-prefix pin ("this checkpoint is the read-only prefix many suffix queries branch
  from, so retention never evicts it"); :75-81 `SAGUARO_CKPT_SPREAD` (checkpoints spread back from
  the end; one checkpoint's running state is "~118 MB at this geometry", :72).
- `engines/qfn/include/strata/program/conv_cache.hpp:1-30` - the retention policy's header comment
  states our architecture's limit exactly: "the KV cache is one arena that holds one branch of
  history at a time - so at any moment the retained checkpoints are a CHAIN ... That is a radix
  cache's tree collapsed onto the one branch of history the session can hold." The root (system
  prompt end) is pinned (:43-49), `pin=N` items never evict (:69-86), `root_length`/`root_index`
  :102-123.
- Strata #9729 IS MERGED here (int-1310a step 4): `engines/qfn/include/strata/program/root_boundary.hpp:57-69`
  (`leading_run_end` - the end of the run of leading same-role turns), read live behind
  `SAGUARO_CACHE_ROOT_RUN` (default ON; `generate.cpp:14175-14180` the read-side scan,
  :27258-27280 the retention side, `root_at` at :27272), `--prompt-cache-root` default 2048
  (`generate.cpp:1045`), `--prompt-cache` default 6 (:1009).
- `engines/qfn/include/strata/core/conversation_snapshot.hpp` - the save/copy/restore API:
  `conversation_kv_save` (:20-22, with `unchanged_tokens`/`reused_bytes` - a retained extent's bytes
  are NOT recopied when the image is reused), `conversation_kv_copy` (:48-49, state-to-state without
  a host image), `conversation_kv_wake` (:52, re-residency after a give-back),
  `conversation_snapshot_restore_prefix` (:152-157 - "the K/V of the image's first `upto` tokens ...
  for a checkpoint of a parked conversation that a new conversation starts with, while the parked one
  stays where it is (ConversationCache::borrows)").
- Disk sessions: `engines/qfn/src/core/session_dir.cpp:1-40` - `--session-dir`, one file per
  conversation on NVMe, idle-priority I/O so a save never holds a decoding slot's reads.
- The slot-copy paths #2511 would make zero-copy: `generate.cpp:16700-16735`
  `SAGUARO_SLOT_COPY_DIRECT` / `direct_slot_copy` (device-to-device `conversation_checkpoint_copy`
  + `conversation_kv_copy`, opt-in, default the host-image path; the comment names the cost:
  "~40-90 ms per admission on a 4-card split", :16697-16699), :18261 `copy_from_slot` (a slot back
  to the main session), :18219-18234 the into-slot direction.

**Admission and the one shared decode step (where the design lands):**
- `generate.cpp:931` - "--serve runs up to this many sequences at once, one token each per batch
  window": the ONE SHARED DECODE STEP. `BT <slot>` lines continue a slot; `BDONE` ends it.
- `engines/qfn/src/core/verify.cpp:4738-4874` `Verifier::stage_batch` - the batch window stages S
  rows (each a token of one slot, `rows[t]`), checks every row against its slot's `max_cells` and
  its `slot_cells` backed bound (`first_row_past_backed`, `engines/qfn/include/strata/core/batch_rows.hpp:30-40`
  - a row past the backed cells "reads VMM addresses the session has given back - the illegal memory
  access the mangonel crashes died of"), grows the host registrations, drops batch graphs a host-base
  move stale (`host_epoch_stale`, :4772), and captures ONE graph pair per row layout
  (`capture_batch`/`capture_commit_batch`, :4786, LRU-evicted, :4774-4791). The graphs bake in each
  slot's POINTERS - that is why the layout is the graph key and why a give-back that moves a base
  refuses or recaptures. `Verifier::batch_serve` drives the windows between requests
  (`generate.cpp:1857`).
- Admission: `generate.cpp:20324-20335` `AdmReq` (a BGEN line carries the request's FULL token ids
  to the engine), :20414-20458 `adm_decide` - it already prefix-matches the incoming prompt against
  what the target slot holds (`own`) and what the main context's chain holds (`main`), and decides
  "read into its slot" vs "the old way" via `slot_admit_direct`
  (`engines/qfn/include/strata/program/batch_read.hpp:128`). Prompts are read one at a time, short
  prompts first (`SAGUARO_ADMIT_SHORT_FIRST`, `serve/qfn_engine.py:311-317`); a BGEN is answered
  `BQ` at once and read beside the decoding slots (`generate.cpp:20406-20408`,
  :15613-15653 `SAGUARO_SLOT_ADMIT`).
- The serve driver: `serve/qfn_engine.py:1056-1094, :1293-1302` - the batch protocol
  (BGEN/BDONE/BSTOP, `INFO batch_slots=N`), the per-slot queues, the VRAM/RAM error classes
  (:351-360).

**The gap (what neither PR nor our tree has today):** no cross-slot physical page sharing - each
conversation's KV is its own arena (or its own elastic slot range), so N live conversations sharing
a prefix hold N physical copies, and a new conversation mounting a shared prefix COPIES the prefix
KV (restore/copy) rather than mapping it; and no leader/follower coalescing - two cold requests
arriving together with a shared prefix match neither the slots nor the main context (neither has
been read), so both read the full prompt (the second only saves itself if a PARKED image or session
file already holds the prefix - `conversation_snapshot_restore_prefix`). The up-sweep's sentence
stands: "Our KV is per-slot/per-conversation ... no cross-slot page sharing."

## 3. The design for us

Two axes, in the order the plan's goal order wants them. Both behind default-off switches until a
card A/B (the house rule every port since 1.3.7 carries - card-prep-137 step 1's switch table).

### 3.1 Axis A - VMM copy-on-write prefix sharing across batch slots (the #2511 twin)

**Where it lives.** The shareable unit is an elastic --batch slot session's QSA K/V arrays
(`QsaState::slot_elastic`, layer.hpp:249-251) - already VMM-backed, already per-slot, already
grown/given back by `session_slot_fit`/`session_slot_rest`. The design shares the PHYSICAL CHUNKS
behind those ranges read-only, at the same virtual offsets, exactly as #2511 does - never the
virtual addresses, which is what keeps the captured batch graphs valid (§3.1.3).

**3.1.1 The primitives (`engines/qfn/include/strata/core/vmm.hpp`, `engines/qfn/src/core/vmm.cpp`).**
Three additions, the #2511 set, on both backends:
- `vmm_map_only(va, bytes, chunk)` and a read-only flag on the map path +
  `vmm_set_access(va, bytes, read_only)` (CUDA: `CU_MEM_ACCESS_FLAGS_PROT_READ`; HIP:
  `hipMemAccessFlagsProtReadOnly` - card-verify, §4). The existing `VmmRange::set_access`
  (vmm.cpp:217-227) stays as-is for the RW path; the RO set is a new call site, and on HIP every
  remap keeps the `flush_translations` discipline (vmm.cpp:412-427).
- Refcounted chunk ownership: `VmmRange::h_` becomes a vector of `std::shared_ptr<VmmPage>` (the
  #2511 `Page`: handle + the device + the give-back path in its destructor - our chunks go back to
  the SLOT BUDGET's free list or `vmm_chunk_free`, never double-handled). The 1:1 paths
  (`map_range`, `unmap`, `release`) keep their exact behaviour when no share exists - the feature-off
  byte-identity gate (§7) rides this.
- A chunk handed to a share is NOT `unmap`+`free`d by the owner's `release()` while another range
  maps it - the shared_ptr refcount is the guard (the budget's chunk bookkeeping -
  `qsa_slot_budget` / the give path's handouts, `docs/SETTINGS.md:2364`'s guard - must see the
  deduped handle set, or `SAGUARO_DEBUG_SLOT_GUARD`'s crossing check fires by design).

**3.1.2 The session-level API (`engines/qfn/src/core/session.cpp` + a new
`engines/qfn/include/strata/core/kv_prefix_share.hpp`, the twin of #2511's `session.hpp:125-137`
additions and pure where it can be).**
- `session_kv_share_prefix(dst, src, prefix_cells)` / `session_kv_privatize_from(s, cells)` /
  `session_kv_needs_privatize(s, cells)` / `session_kv_shared_cells(s)` /
  `session_kv_has_read_only(s)` / `session_kv_privatize_bytes(s, cells)` - per QsaState, over the
  slot_elastic ranges; the pure decision halves (which cells may share: complete pages only, strictly
  below the prefix, same format/device/geometry, the source's page table identity over the shared
  extent) go in the header so a CPU test pins them (the house pattern: `kv_elastic_vram.hpp` and
  `kv_prefix_keep.hpp` are both pure + unit-tested).
- The share happens where a conversation mounts a prefix it does not hold: the admission paths
  (`generate.cpp:18052` `slot_admit_fit` / `direct_slot_copy` :16704 / `copy_from_slot` :18261) -
  when the source is a LIVE slot or the main session whose prefix extent is shareable,
  `share_prefix_from` maps it and only the unshared tail is backed + copied; when the source is a
  parked image or a session file, today's restore stands (the RAM->VRAM copy is unchanged - axis A
  shares VRAM pages, not host images).
- `privatize` guards EVERY write path into a possibly-shared state, the #2511 list mapped onto ours:
  the admission read (before a slot read writes cells), `conversation_kv_restore` /
  `_restore_prefix` / `_copy` (conversation_snapshot.hpp:42-58 - a restore overwrites cells), the
  checkpoint rewind (a restored checkpoint's cells diverge from the shared prefix below its end),
  `session_zero`/pos-0 resets (`drop_shared_slot`'s twin: unmap the shared mappings to 0 before the
  overwrite, never CoW-allocate a discarded prefix), the give-back `session_slot_rest`
  (session.hpp:128-131 - the refcount keeps the physical chunk alive for the sharers; the owner's
  cells are already in its host copy, so nothing is lost), the trims, and the vision/mrope set.
  The O(1) fast path is the point: `needs_privatize(pos)` false (pos past `read_only_end`) means a
  normal decode never synchronizes - the same shape as #2511's "zero device sync on normal forward
  decode past the shared prefix".

**3.1.3 How it fits the one shared decode step.** The batch window
(`Verifier::stage_batch`, verify.cpp:4738) stages every active slot's row into ONE graph pair whose
captured nodes bake in each slot's POINTERS (pool bases, page tables, the residency map - the reason
the row layout is the graph key and `host_epoch_stale` drops stale graphs, verify.cpp:4772). The
design keeps every captured pointer valid by construction:
- A slot's VA range is reserved once and never moved by sharing - `share_prefix_from` maps an
  EXISTING physical chunk into the slot's EXISTING reserved range at the same offset (the #2511
  "identical virtual offsets" rule). The decode kernels read through the slot's own `page_table`/
  pool pointers exactly as today; a read-only shared page reads identically to a private one (the
  bytes are the bytes), so decode is bitwise unchanged and NO graph recapture happens for a share.
- A mapping CHANGE (share, privatize, drop) happens only at a settle point - the contract
  `session_slot_fit`/`session_slot_rest` already carry ("Only with no window touching the session in
  flight", session.hpp:124-131; the serve loop's `slot_settles`/`wait_commit` drains, the shape
  #2511's `privatize_slot` uses: pipe_land/commit_settle/wait_commit then the device sync). The
  decode step itself never sees a remap in flight: a window launch between a slot's settle and its
  next write is already excluded by the admit/restore discipline, and `first_row_past_backed`
  (batch_rows.hpp:36) keeps refusing rows past the backed bound - the shared extent COUNTS as
  backed (it is mapped), so the check needs no change beyond `session_slot_backed` counting the
  shared cells (it does: they are mapped chunks).
- The one decode-adjacent hazard is a give-back under a sharer: `session_slot_rest`/`trim` unmaps
  the owner's chunks - with the refcounted Page, the unmap drops the OWNER's mapping and the chunk
  stays physical while a sharer maps it; the budget's free-list handout must not re-issue a chunk
  that is still mapped elsewhere (the refcount + the `SAGUARO_DEBUG_SLOT_GUARD` crossing check are
  the two guards; the guard already aborts on a double handout, SETTINGS.md:2364).
- Layer split (mangonel's 4-card shape): every stage's slot session shares INDEPENDENTLY on its own
  device (the #2511 wiring loops `for k = 0..stages` in `privatize_slot`/`drop_shared_slot`); the
  cross-stage copy (`direct_slot_copy`, generate.cpp:16704) keeps its shape - it copies the running
  state and the tails; the shared prefix extents share per stage. The geometry check (same device,
  same granularity, same QsaState layout) is per stage.

**3.1.4 Switches.** `SAGUARO_KV_PREFIX_SHARE` (default off until the card A/B; the one switch, the
house pattern - read once, `=0` declines, listed in `serve/env_switches.py` via
`tools/saguaro/gen_env_switch_table.py` and classified in `tools/test_repeatable_switches.py`).
Gates, all already-existing facts: `--batch > 0`; the target slot session is elastic
(`slot_cells >= 0`); `vmm_available(dev)` (vmm.cpp:131) on every stage's device; the state is NOT
streamed (`kv_mode == 0` - §3.1.5); same format + geometry + device on both sides. The load line
rides `vmm_reason()`'s one-line discipline (vmm.hpp:35-38): ENGAGED or the fallback reason per card.

**3.1.5 What is deliberately NOT shared (first scope).** (a) The streamed layers' host copies
(`kv_mode == 1`): the authority is pinned RAM and the VRAM window is a cache - the duplication there
is RAM, a different axis (a host-page sharing design would be its own plan; `kv_prefix_keep.hpp`'s
per-conversation region keep is the prompt-path cousin). (b) The MTP/DMTP drafter's ring (a streamed
state, `kv_plan` mode 2 - #2511 excludes theirs too). (c) The GDN/PLE/indexer running state - it is
copied by `conversation_checkpoint_copy` (generate.cpp:16727) and is small beside the K/V; sharing
it would need #2553's positional-cell machinery for no measured win at 1-2 chats. (d) Parked-image
and session-file restores (the H2D copy path stands). (e) The prompt staging loan
(`kv_prefix_keep.hpp` - per-conversation, off by default).

### 3.2 Axis B - leader/follower coalescing of concurrent cold prefix reads (the #2553 twin)

**Where it lives.** Our engine already receives the full ids at BGEN time
(`AdmReq::ids`, generate.cpp:20333) and already prefix-matches them at admission against the slot's
cache and the main context's chain (`adm_decide`'s `own`/`main`, :20429-20438). The #2553 gap is
only the IN-FLIGHT sibling: two cold requests together match neither (neither has read). The design
needs no PHEAD/PFREE protocol (theirs exists because basalt's prompt handles live Python-side; ours
live in the engine's admission queue):
- The engine keeps the held-prompt table it already half-has (the queued/reading BGENs' ids): an
  arriving BGEN matches its ids against every queued/reading request's ids (the same
  `conversation_prefix` walk, conversation_cache.hpp:281-294, reused); a match of at least
  `SAGUARO_PREFIX_COALESCE_MIN` tokens (their `prefix_min`; a new switch, default e.g. 4096, tuned
  from the agent workload's prompt-length distribution) makes the follower WAIT on the engine's
  admission queue instead of reading - our admission is already one-read-at-a-time with a
  short-first priority (`SAGUARO_ADMIT_SHORT_FIRST`, qfn_engine.py:311-317), so the wait rides the
  existing queue and the existing yield rule (a much shorter request may still ask the leader to
  yield - their `_prefix_blocked`'s half-length rule is the reference).
- When the leader's read publishes its checkpoints (the root + turn + periodic cuts the read saves -
  generate.cpp:27402's `cuts`), the follower's turn on the admission queue re-runs `adm_decide`:
  its `own`/`main` match now hits the leader's published chain and it reads only the tail. The exact
  cuts only at shared boundaries rule (#2553's `shared_prompt_cuts`, shared_prompt.cpp) maps onto
  our cut set as: do not ADD cuts for a lone request (today's chunking is unchanged) - the leader's
  read already cuts at the root/turn/grid points; the follower benefits from whatever the leader
  published that is a prefix of it.
- Serve side: NO server.py change (the engine decides; the BQ answer already tells the driver
  "queued"); qfn_engine.py gets the log line only (the `INFO prefix_min=N` twin + a wait/reuse line
  in the DONE/BDONE figures' family). The Python-side prefix bookkeeping (#2553's
  `EnginePrefixes`) has no counterpart we need - the engine holds the ids.

**3.2.1 Composition with axis A.** With axis A in, the follower's admission becomes a SHARE of the
leader's published prefix extent (map, no copy) instead of a `conversation_kv_copy` - the two axes
compose exactly as §1.3 says: coalescing reads the prefix once, sharing holds it once. Without axis
A, axis B alone still saves the re-READ (the 1.68x cold-burst shape) but not the copy or the VRAM.

### 3.3 Order and fit to the 1-2-chats goal

Axis A first: it is the VRAM + admission-copy item, and the 1-2-chats goal (DIVERGENCE.md:531-537 -
"upstream serves one conversation; we run 1-2 chats at a time on 4 T4s", 2 chats +40% already
banked) is a CAPACITY goal: the second chat's prefix should cost zero extra VRAM and zero copy. Axis
B second: it is the cold-burst TTFT item, which at 1-2 chats is small (the second chat usually
matches a checkpoint already) but is the agent fan-out item (several new chats at once - the
workload shape the plan's "agent workloads" names). Both are capacity/latency, not decode-throughput
items: neither changes a decode kernel, a sampling decision or a token.

## 4. Risks

1. **Read-only VMM mappings have NO hardware CoW** - a write to a shared page is a GPU fault (an
   illegal access that ends the engine, the class `first_row_past_backed` exists to pre-empt), not a
   trap. Every write path must privatize first; a missed path is a crash, not wrong output. #2511
   guards nine paths; ours are more numerous (the admission read, restore/restore_prefix/copy, the
   checkpoint rewind, zero/pos-0, the give-back, the trims, vision/mrope, the slot-takeover copy
   generate.cpp:16780-16792) - the guard list IS the correctness surface, and the off-card tests
   must walk every one (the #2511 test's boundary-straddling COW byte-preservation check is the
   pattern).
2. **Give-back vs sharers (the refcount corner).** A chunk shared with k slots must not return to
   the budget's free list - or be `vmm_chunk_free`d - while any mapping exists; and a chunk the
   budget RE-ISSUES to another owner must not still be mapped by a sharer. Double-handout is exactly
   what `SAGUARO_DEBUG_SLOT_GUARD` aborts on (SETTINGS.md:2364) - the guard is the test. The
   exit-time discipline (vmm_exit.hpp, P124e round 9: at exit the kernel reclaims) extends to the
   shared handles.
3. **Layer split multiplies the surface.** Four stages x (share + privatize + drop + give-back) per
   admission; a stage's VMM range is per-device; the cross-stage copy must not copy a shared extent
   (it would defeat the share). The #2511 wiring's per-stage loop is the template; the risk is a
   path that assumes one stage.
4. **HIP.** `hipMemAccessFlagsProtReadOnly` support on ROCm 7.1 / gfx1201 is UNVERIFIED for our
   build (the tree only ever sets ReadWrite, vmm.cpp:404); the translation-flush quirk
   (vmm.cpp:412-421, RX 9070 XT + ROCm 7.1: a shader within ~1 ms of a map still saw "not mapped")
   applies to every share/privatize remap. Mortar's A/B answers both; until then axis A is a
   CUDA-card feature and the HIP build keeps the switch off (the load line says why).
5. **P40 (sm_61).** CUDA VMM on Pascal is not proven in this tree (no P40 elastic-KV line was found
   in the docs; the GLM `_KV_GB` community run, BENCHMARKS.md:40, suggests it works). The per-device
   check (vmm.cpp:102) makes this a runtime question answered by the load's `vmm_reason()` line -
   no code risk either way; if Pascal lacks it, paul keeps today's path.
6. **Metal.** No VMM at all (vmm.cpp:443-457): the feature is off on the mac box, permanently, for
   axis A. Axis B is backend-neutral (admission logic) and would work there - but the mac box runs
   1 chat, so neither axis is its item.
7. **Checkpoint/session-file interaction.** A captured image READS shared pages (fine - reads are
   what sharing is for); a restore WRITES (privatize first). The `unchanged_tokens`/`reused_bytes`
   retention (conversation_snapshot.hpp:17-22) must treat a shared extent as retained-by-mapping
   (its bytes cannot change under the share - that is the read-only guarantee), or the reuse
   accounting double-counts. The session file's bytes are unchanged (the K/V content is identical).
8. **Exactness.** No arithmetic changes - the decode kernels read the same bytes through the same
   VAs - so the gate is bitwise identity (greedy tokens + logprobs, the #2511 `max |d_logprob| = 0`
   shape), and any divergence is an operational bug (stale mapping, missed privatize), which is
   exactly what the fault class in risk 1 would surface as. The feature-off arm must be
   byte-identical to today (the house gate: every port since 1.3.7 ships an OFF path that is the old
   path - the `sfx_skip=0`/`grid_pad` identity pattern).
9. **Graph capture vs mapping changes.** A slot joining a batch layout captures its graph
   (verify.cpp:4774-4791, LRU-evicted); the share must be in place BEFORE the capture (the VA is
   stable either way, but a capture mid-remap would bake a torn state - the settle discipline
   covers it; the `host_epoch` precedent, session.hpp:198-204, is the pattern for "mapping moved ->
   refuse/recapture" should a path ever need it).
10. **Axis B's wait interacts with the yield rules.** The short-first admission
    (`SAGUARO_ADMIT_SHORT_FIRST`) and the stall watchdog (qfn_engine.py:713-746 - a request whose
    engine prints nothing for a window is ended) must both see a coalescing follower as ALIVE
    (a heartbeat/wait line, their `PREFIX_BEAT_S` shape) or the watchdog ends a waiting request.
    The admission queue's bound (their `64 + 4 * batch` permit cap) needs our twin or a burst of
    fan-out chats grows the queue without bound.

## 5. Expected gain (T4 x4 / P40 / RX 9070 XT / Metal, 1-2 chats, agent workloads)

Byte arithmetic at OUR geometry (Qwen4-35B-A3B, geometry.hpp:86-106): 40 layers, `qsa_interval` 4
(:27) -> **10 QSA layers** (:80); int8 KV = 1,056 B/cell/layer (kv_stream.hpp:5: a 4-cell page is
4,224 B int8 - 2 KV heads x 256 dim x 1 B codes x 2 (K,V) + scales); -> **10,560 B/token ~= 10.3
KiB/token**. So a shared prefix of P tokens costs ~P x 10.3 KiB of VRAM PER CONVERSATION:

| shared prefix P | per conversation (int8) | fp16 (`--kv` default, generate.cpp:747) |
|---|---|---|
| 8K  | ~83 MiB  | ~165 MiB |
| 16K | ~165 MiB | ~330 MiB |
| 30K | ~310 MiB | ~620 MiB |

(#2511's measured point is the same shape: 178 MiB/slot at 16K on their box, `--kv int8`.)

- **T4 x4 (mangonel, 16 GB x4, layer split - the live 1-2-chats box, DIVERGENCE.md:531-537).** Two
  chats sharing an 8-30K system prompt: axis A saves ~83-310 MiB of VRAM (int8) - ONE physical copy
  instead of two - which on a 4-card split is ~21-78 MiB per card going back to the expert cache
  (fewer CPU-pool misses, or context headroom). A new chat branching from a LIVE sibling's prefix
  admits by mapping (~1 ms, #2511's measured share cost) instead of copying the prefix: the direct
  slot copy is ~40-90 ms per admission on a 4-card split (generate.cpp:16697-16699), and the
  default host-image path is worse again. Decode: UNCHANGED (same bytes through the same VAs - the
  gain is capacity + admission latency, not tok/s; #2511's single-slot ABBA measured +0.16%, noise).
  The agent-workload shape (several chats per client, each a new conversation mounting the same
  system prompt + tools) is exactly the case: today every new chat either re-reads the prefix (cold)
  or copies it (checkpoint hit); with axis A it holds it once.
- **P40 (paul, 24 GB, sm_61).** Same arithmetic; gated on the load line's VMM verdict (risk 5). If
  VMM is absent there, axis A is off on paul and nothing changes - the report's card test (§7) puts
  the one-line check first.
- **RX 9070 XT (mortar, gfx1201, HIP).** The HIP VMM path (ROCm 6+, vmm.cpp:259): same saving; the
  card is decode-bound (the GRID_PAD item, up-sweep §2.1, is a DECODE-speed item - +20-21%), so
  axis A's gain here is capacity + admission like the T4's, pending the read-only-flag check
  (risk 4). The translation-flush discipline (vmm.cpp:412-421) is the known HIP tax on every remap.
- **Metal (M2 Max).** No VMM (risk 6): axis A off, no gain, no change. Axis B (admission logic) is
  backend-neutral but the mac box runs 1 chat - neither axis is its item.
- **Axis B (both axes' cold-burst case).** N concurrent NEW chats sharing a P-token prefix: the
  prefill work drops from N x P to ~1 x P + (N-1) tail reads. #2553's measured point: 1.68x
  end-to-end on a 6-slot 30K burst (22.5 -> 13.2 s; 6 full reads -> 1 leader + 5 copies, TTFT
  2.5-12.8 s -> 3.6 s). At 1-2 chats the saving is small (the 2nd chat usually matches a
  checkpoint/parked image); it is the AGENT FAN-OUT item - several new conversations starting
  together, the shape an agent workload produces - and it composes with axis A (the follower then
  SHARES the leader's published extent instead of copying it).

## 6. Cost in hours (estimates; no code written here)

Axis A (the #2511 twin):
- VMM primitives (map_only / RO set_access / refcounted Page, both backends) + off-card tests:
  16-24 h.
- Session-level share/privatize/needs/drop API + the pure decision header + its CPU test: 12-20 h.
- The guard integration (every write path in §3.1.2, the settle discipline, the give-back refcount
  corner, the budget accounting dedup + the slot_mem_note/backed lines): 12-20 h.
- Admission integration (share-at-mount in slot_admit_fit/direct_slot_copy/copy_from_slot, the
  deferred-admit shape for the empty-idle-slot spike, the switch + the load line + the env-switch
  table + the repeatable-switch classification): 8-12 h.
- Off-card test suite (the guard-walk tests, the byte-identity OFF arm, the boundary COW test):
  8-12 h.
- Card A/B (the manager's; §7): 8-16 h.
Total: **~65-105 h** (vs #2511's 23 files / +1020 - ours is the same mechanism on a bigger tree:
generate.cpp is 30,952 lines, the guard paths are more numerous, the layer split multiplies them).

Axis B (the #2553 twin):
- Engine held-prompt matching + the wait/rematch on the admission queue + the heartbeat/watchdog
  interaction + the queue bound: 16-24 h.
- The exact-cuts rule (no new cuts for a lone request; the follower rides the leader's published
  cuts) + the switch/threshold + the log lines: 8-12 h.
- Tests (off-card admission-walk tests; the cold-burst card A/B): 8-12 h + 8 h card.
Total: **~35-50 h**.

Both together: roughly one 1.4.0-cycle item each; axis A is the one the 1-2-chats capacity goal
wants first (§3.3).

## 7. The card test that would prove it (the manager's list - none run here)

No GPU work was run or is run by this report (the run rules). The card tests, per host, in the
bench/card-138 shape (the card batch runner's `card_ab.py`: one build per arm, the arm order
rotated per rep, the registry's gates - EXACTNESS greedy token equality against the base arm, the
speed reported not required):

1. **mangonel (4x T4) - axis A, the decisive test.** Arms: `SAGUARO_KV_PREFIX_SHARE=0` vs `=1`
   (one build, the env arm - the house shape). Workload: slot 0 reads a 16K shared prefix (the
   agent system-prompt shape), slot 1 admits from it (the share), both decode 32+ tokens; then a
   mid-prefix rewind (the boundary COW), a pos-0 reset (the drop), and a give-back/trim (the
   refcount corner) with `SAGUARO_DEBUG_SLOT_GUARD=1` and `SAGUARO_DEBUG_VA=1` on. Gates: greedy
   tokens + logprobs bitwise identical to the OFF arm (the #2511 `max |d_logprob| = 0` shape); the
   `slot_mem_note`/`session_slot_backed` lines show the shared prefix counted ONCE (the VRAM delta
   - the ~165 MiB figure of §5); slot 1's admission ms (the share vs the copy); zero ERR/fault
   lines across the whole run. Reps: ABBA, the card runner's rotation.
2. **paul (P40) - the one-line gate first.** The load's `vmm_reason()` line: ENGAGED or the
   fallback reason. If unavailable: record and stop (axis A is off there by design). If engaged:
   the same A/B as (1).
3. **mortar (RX 9070 XT, HIP) - axis A.** The same A/B as (1) on the HIP build, after the
   read-only-flag + translation-flush check (risk 4) - a short share/privatize/decode smoke before
   the full A/B; the `SAGUARO_DEBUG_VA` map/unmap lines sanity-checked on the remaps.
4. **mac (Metal).** One load line confirming the off reason ("this build has no virtual memory",
   vmm.cpp:445) - nothing else to run.
5. **Axis B (any host with --batch >= 2).** The cold-burst A/B: N=2-4 concurrent NEW chats sharing
   a 30K prefix, OFF vs ON: the engine log shows 1 full read + (N-1) tail reads (the PP lines'
   token counts - #2553's proof shape), the followers' TTFT, and the greedy identity of all N
   answers against the OFF arm; plus the watchdog-interaction check (a follower waiting past
   `ENGINE_SILENCE_S`'s window is still alive - risk 10).
6. **Off-card (runnable now, at implementation time - none named by this design plan):** the pure
   decision halves (the share-eligibility walk, the privatize extent walk, the admission match/
   wait) as CPU unit tests beside `kv_elastic_vram.hpp`/`kv_prefix_keep.hpp`'s pattern; the
   feature-off byte-identity arm; the guard-walk test over §3.1.2's path list.

## 8. Open questions

1. **P40 VMM (sm_61):** unproven in this tree - the load's `vmm_reason()` line answers it in one
   run (§7.2). No code consequence either way.
2. **HIP read-only access flags** on ROCm 7.1 / gfx1201: unverified for our build (the tree only
   sets ReadWrite, vmm.cpp:404) - a mortar card check (§7.3).
3. **The live T4 configs' `--kv` mode** (int8 vs the fp16 default, generate.cpp:747): the configs
   are outside this worktree; the §5 table carries both. It scales the saving 2x, nothing else.
4. **Axis B's threshold** (`SAGUARO_PREFIX_COALESCE_MIN`): their `prefix_min` is engine-published;
   ours should be tuned from the agent workload's prompt-length distribution (the divergence log's
   LCP lines, conv_cache.hpp:272-288, are the data source).
5. **The host-copy (RAM) sharing axis** for streamed layers (`kv_mode == 1`): the duplication there
   is pinned RAM, not VRAM - a separate design, deliberately not scoped here (§3.1.5a).
6. **Whether the manager scopes axis A now:** the 1-2-chats goal is served today by the checkpoint
   path (the root pin + `pin=N` + #9729's merged root scan); axis A is the VRAM-headroom +
   admission-copy item on top of it, not a throughput item. The report's recommendation: scope axis
   A first if the expert cache's VRAM pressure on mangonel is the binding constraint (the
   `slot_mem_note`/budget-free lines say), axis B if the agent fan-out's cold-burst TTFT is.

## 9. Run record (what changed, files, tests, process)

- **What changed:** this report only. No code, no build file, no generated file
  (`serve/qfn_engine.py` and `engines/qfn/serve/server.py` untouched - the generator rule is not
  owed), no test touched. The plan is DESIGN ONLY, NO CODE, and was carried out as such.
- **Files:** `REPORT-plan-kv-prefix-share.md` (this file - committed by named-path force-add past
  the shared info/exclude, which names it at its line 1271, verified via `git check-ignore` without
  reading the file - the house way). Inputs left uncommitted under `scratch/` (gitignored,
  .gitignore:22): `scratch/REPORT-up-sweep-1213b.md` (the cited report, recovered from git history
  commit `71f05ad696` - the original path is outside this worktree and was NOT read; the recovery
  is disclosed above and is the 1213/1214 surveys' pattern), `scratch/kv-prefix/pr2511-body.md`,
  `scratch/kv-prefix/pr2553-body.md`, `scratch/kv-prefix/pr2511.diff`, `scratch/kv-prefix/pr2553.diff`
  (the upstream PR bodies + diffs, `gh api`, fetched 2026-12-14). `PLAN-plan-kv-prefix-share.md`
  and `scratch/` left uncommitted per the plan's "Commit only the REPORT".
- **Tests run:** NONE - the plan names no test module (it is a design task; there is no code to
  test). The off-card and card tests the DESIGN would need are listed in §7 for the implementation
  run and the manager. No GPU of any kind was touched: no CUDA/HIP test binary, no engine, no
  server, no `nvidia-smi` load - the run rules' ban held; the card list (§7) is the manager's.
- **Method:** the plan's steps in order - (1) the cited REPORT recovered from git history and its
  lines 358-365 read; (2) the upstream PR code read via `gh api` (both bodies, both full diffs,
  both PR states/head SHAs recorded above); (3) our matching code read (the file:line set in §2,
  every cite opened at this HEAD); (4) this report written. No sub-agents, no questions asked,
  relative paths only, no `cd`, no `git stash`, no `git add -A`, scratch under `scratch/` only.