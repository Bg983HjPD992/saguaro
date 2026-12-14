# REPORT-check-ds4-engram-barrier

Task: F2 - the DS4 cross-device Engram staging barrier + queued-for-room END (hang/race class),
§1.4 F2 of `REPORT-up-forks-1213.md` (miomao656/basalt 90ca50d379ed, e551a7c0beee, 52c748ad51f1,
2aa5405e6926, fd420d48f70f). Base: saguaro/q1-rel-139 (= v1.3.9). Run: static-first audit, no GPU,
no sub-agents, relative paths only, scratch under `scratch/check-ds4-engram-barrier/`.

## Verdict

**DOES-NOT-APPLY.** The DS4 cross-device Engram staging barrier is PRESENT in this tree, in the
upstream fix's own shape: before a group's Engram staging slot is refilled, the group's reader waits
for EVERY card's copy out of it - not just this card's - via each mate's `eg_copied_seq` reaching the
right chunk's seq AND a `cudaEventSynchronize` of that mate's copy event. The bug the item guards
against (a slot reused after only THIS device's copy, hanging or corrupting a layer split) does not
exist here. No code changed; nothing to credit in NOTICE.md (no port).

The plan's flagged anchor - the per-device wording at `src/ds4/ds4_model.cu:850-852` ("of the chunk
whose copies out of the slot THIS DEVICE last issued") - resolves to: `eg_copied_seq` is a per-device
counter BY DESIGN (each device tracks its own last-issued copy seq); the reader collects and waits for
ALL devices' counters. The wording describes counter OWNERSHIP, not barrier SCOPE. It is not a
per-device-only barrier.

## The item's question, answered

Upstream (90ca50d379ed): "an Engram staging piece waits for every card's copy out of it, not just
this card's." Ours, `src/ds4/ds4_model.cu` `run_dev_chunks`'s `read_eg` lambda (:22926-22943):

```
auto read_eg = [...](int k) {
    const int sl = k % 2;
    if (k >= 2)
        for (int j : eg_mates) {                       // every device that copies from this slot
            Chunk& m = *chunks[(size_t) j];
            if (!eg_wait_seq(m.eg_copied_seq[sl], run.seq[(size_t) k - 2], k)) return;
            cudaEventSynchronize(m.eg_ev[sl]);         // ... and its copy is DONE, not just issued
        }
    for (int li : egs) { ... engram_rows(... c.eg_host[sl] + ...); ... }
    c.eg_read_seq[sl].store(run.seq[(size_t) k], std::memory_order_release);
};
```

- The wait (:22928-22933) runs over `eg_mates` before the slot `sl` is written with chunk k's rows.
  It waits for chunk `k-2`'s copies out of `sl` (`run.seq[k-2]`, the same slot: `(k-2)%2 == k%2`).
- `eg_wait_seq` (:22915-22921) spins on the atomic seq, ending on `eg_abort`/`past_halt` (a failed
  device or a Stop ends the wait rather than hanging it - the #539 hang class the comment at
  :22911-22914 records).
- The `cudaEventSynchronize(m.eg_ev[sl])` makes it a "copy OUT" (completed DMA) barrier, matching the
  upstream wording, not merely an "issued" barrier.

### The wait set is complete (`eg_mates`, :22907-22910)

```
const int eg_src = egs.empty() ? di : eg_src_dev(di);
std::vector<int> eg_mates;   // the devices whose copies read this one's slots (this one too)
for (size_t j = 0; j < devs.size() && eg_src == di; ++j)
    if (chunks[j] != nullptr && devs[j].grp == d.grp && eg_src_dev((int) j) == di) eg_mates.push_back((int) j);
```

- `eg_src_dev` (:24433-24441): a tensor-parallel group's rows are read once by its first member
  (`G.mem[0]`); alone (`G.mem.size() < 2`) or on the flow / a member without `eg_host`, each device is
  its own source (`return di`). So a device copies from `di`'s slots iff `eg_src_dev(j) == di`.
- `eg_mates` is exactly that set, intersected with `di`'s group. A layer's members are exactly its
  group's members (`l.nm = groups[l.grp].mem.size()`, :5116-5117; `l.dev = groups[l.grp].mem[0]`,
  :5116), so an Engram layer's copiers are all in the reader's group - the `devs[j].grp == d.grp`
  filter drops nothing that copies. No cross-group Engram copies exist.
- The reader waits for ITSELF too (`j == di` satisfies the predicate when `di == G.mem[0]`), so the
  single-device half is included in the same loop.

### The store side matches (`eg_copied_seq`, `eg_ev`)

- Each device issues its Engram copy in `layer_chunk` (:21987-22013): `Chunk& src =
  *chunks[eg_src_dev(l.dev)]` (:21991), `cudaMemcpyAsync(c.eg_rows, src.eg_host[slot] + ...,
  HostToDevice, s)` (:22004), `cudaEventRecord(c.eg_ev[slot], s)` (:22005). The event is recorded
  happens-before the seq store below.
- After the chunk's layer loop, the device stores `c.eg_copied_seq[slot].store(wp.win, release)`
  (:23129, `wp.win = run.seq[k]` at :23015). Guarded by `!egs.empty()` - exactly the devices that
  copy: `egs` (:22900-22903) is the device's non-MTP Engram layers, and an MTP layer can never carry
  Engram (`l.mtp` `continue`s at :4948 before the `l.eg` assignment at :4976-4977; `Layer::eg`
  defaults to -1 at :968). So a device that copies always stores, and one that does not never blocks a
  reader.
- `win_seq` is a single monotonic counter across runs (:1249; `run.seq.push_back(++win_seq)`, :24650),
  so the seq comparisons are well-ordered across runs and never alias.

### Both fleet shapes are correct

- **tp=1 pure layer-split** (each GPU its own layers; groups of one, formed at :4822-4836):
  `eg_src_dev` returns `di` (`G.mem.size() < 2`), each device reads its own rows into its own slot,
  `eg_mates = {di}`. The k>=2 wait covers the device's own copies - correct and sufficient; there are
  no cross-device copies to barrier.
- **tp>1 tensor-parallel** (groups of N): the group's lead reads once, every member copies from its
  slots, `eg_mates` = the group. The barrier is present and needed. (Introduced with tensor parallel:
  git 67f69d1e87 / 68c0f31442 "tensor parallel on several GPUs" - present since the shared-Engram
  path has existed.)

Either way the slot's reuse waits for every card's copy out of it. The item's hang/race is closed.

### The DS4_EG_LATE and prefetch paths keep the barrier

- DS4_EG_LATE (a one-chunk run, `eg_late`, :22993): the layer waits for its own table's rows via
  `eg_layer_seq` (:21992-22002), but the copy-out and the `eg_copied_seq` store are the same
  (:22004-22005, :23129); the reader's k>=2 wait still guards the slot refill.
- EgPrefetch (`eg_pf`, :22934-22941): `read_eg` still runs the k>=2 wait and still writes
  `c.eg_host[sl]`; the prefetcher only gates WHEN the rows are ready (`wait_unit`/`finish_unit`). The
  staging-slot barrier is unchanged.

## The item's other facets

- **Queued-for-room END** ("a request queued for room should END, not hang"): PRESENT and pinned.
  `serve/qfn_engine.py` carries the room-wait bound - `ROOM_ELDER_TRIES`/`ROOM_ELDER_WAIT_S` (:2792-2793),
  `room_elders`/`room_blocked` (:1372-1373), the elder promotion (:2847-2848) and the `ContextTooLong`
  refusal for a prompt too large for the context. A request no slot has room for becomes an elder after
  its bound (new requests wait behind it so the running ones end), or is refused at once with its sizes
  - it ENDs, never hangs. NOTE: this file's header states "This file is the source: edit it directly";
  the run brief's `engines/qfn/serve/server.py` + `tools/saguaro/extract_qfn_engine.py` route does not
  exist in this tree (the generator was deleted by ancestor 3b064de7d9, per git history). Moot here -
  no change was needed.
- **Stall naming** ("a stall names its layer"): PRESENT - `ds4_model.cu:855-858` (`at`/`at_k`/`at_il`,
  the serve watchdog's report of a run that stopped moving, #539/#494, "which device waits for what").
  Already-HAVE per `REPORT-up-forks-1213.md` §1.5 item 4.
- **--stall-stacks dump** (52c748ad51f1, a plan "small follow-on"): NOT present in this tree (zero
  hits for `stall-stacks`/`stall_stacks`/`STALL_STACKS`). An upstream-only optional diagnostic; our
  tree has the stall watchdog naming the device+layer but no every-thread stack dump. Not a bug.
- **Failed-prompt workspace return** (2aa5405e6926, a plan "small follow-on"): the counterpart here is
  the borrow/lend expert-slot hand-back (`borrow_begin`/`borrow_end` :24037+, `hold_lent`/`lend_unhold`
  :23855/:23898, with DS4_CHECK_LEND verifying the hand-back), which exists and is called on the run's
  end and failure paths (:25067, :11391, :13068). The upstream "short-prompt workspaces" wording is
  basalt-specific. Not a bug.

## Files changed

None. No engine, source, header, test, serve or doc file was edited or created. The sole committed
artifact is this REPORT (force-added by name past the shared `.git/info/exclude` that names it, the
house way - verified via `git check-ignore`). The up-forks report was read from this repo's own git
history (`git show 0a22a7d0aa:REPORT-up-forks-1213.md`) into `scratch/check-ds4-engram-barrier/`
(not committed; scratch/ is gitignored).

## Tests run and results

- `serve/test_room_wait_bound.py` (the plan's named room-wait anchor; CPU-only against fake engines):
  `nice -n 19 /opt/llm/saguaro/.venv/bin/python -m unittest serve.test_room_wait_bound -v` -
  **Ran 6 tests, OK** (11.3 s). NeverIdleServer, SeveralWaiting (x2), CancelWhileWaiting (x2),
  TooLarge (x2 - the refusal and the within-context wait). Confirms the queued-for-room END half.
- No other test module run: the plan names only this one, and the verdict is DOES-NOT-APPLY (no fix to
  test). No GPU was touched - no CUDA/HIP binary built or run, no engine, no nvidia-smi.

## The card test owed

None owed by a code change (there is none). The static trace answers the item's question. If the
manager wants runtime confirmation of the hang class, it is the already-listed `REPORT-up-forks-1213.md`
§9 item 8: DS4 layer-split stress on mangonel/paul 2x/4x T4 - shape: a multi-chunk prompt (nk >= 4 so
the k>=2 slot reuse actually cycles both staging slots) run back-to-back with a decode round between,
on a tp>1 shared-Engram shape so the cross-device wait is exercised; arms: shared (default) vs
`SAGUARO_DS4_EG_SHARE=0` (each device its own); bar: no hang, no watchdog `at`/`at_k`/`at_il` stall
report, answers bit-stable across repeats. Optional, not gating.

## Open questions / observations

1. **Run-boundary reads (k=0,1) do not wait** - traced and closed, not the item's bug. `read_eg`
   waits only for k>=2 (a run's first two chunks have no predecessor within the run to wait for). This
   is the same "wait for k-2" shape as the `emb_host` (:23041) and hand-off (:23120-23122) staging
   paths - long-standing, stress-tested. It is bounded by: prompt runs are serialized (they share the
   per-device `Chunk` buffers - two could not overlap without corrupting each other regardless of the
   seq wait); the head stream is synced at every `forward_chunks` end (:25092); and any intervening
   decode round is stream-ordered after the prior run's copies on the same `d.st`, so the prior run's
   last copies are done before the next run's first host-side write. Not a cross-device-barrier gap;
   disclosed for completeness. If ever suspected, the §9 item 8 stress (above) is the confirmation.
2. **--stall-stacks** remains an optional upstream diagnostic this tree does not carry (see above) -
   a candidate follow-on only if the manager wants stack-level stall dumps; not required by the item.

## Run-brief conformance

No GPU of any kind (nothing built, no engine, no nvidia-smi); no sub-agents; no questions asked;
relative paths only (plus the pre-approved venv python); never any path outside the worktree (the
up-forks report was read from this repo's git history, not a sibling worktree); no `cd`/`cd ..`/
`git stash`/`pkill -f`/`pgrep -f`; scratch only under `scratch/check-ds4-engram-barrier/`; `git add`
named-path only (never `-A`); no Co-Authored-By/Claude-Session/Assisted-by trailers;
`serve/qfn_engine.py` untouched (and no change was needed).