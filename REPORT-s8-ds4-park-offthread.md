# REPORT - S8: DeepSeek parks and restores conversations off the serve thread, into preallocated buffers (parity audit item 11)

Work in progress: step 1 (the audit of today's path) below; the change, the tests and the build
follow in the later sections as the steps land.

## Step 1 - today's park / restore path

ref/AUDIT-engine-parity.md:200-202 scores DS4 "partial": `slot_put`/`slot_take` run on the request
path, the RAM slots sit under a budget but there is no background mover. What that is in the code,
and what each part costs the serve thread:

**Where it runs** (`src/ds4/ds4_main.cpp`, the serve loop; one thread serves every conversation):

| what | where | called from |
|---|---|---|
| park a conversation (`slot_put`) | :1091-1144 | :1579 (a prompt that does not continue the state: park, then take another back), :2392 (a conversation giving its elastic room back), :2804 (its request ended, the elastic pool ran short), :3417 (the parallel engine ended), :3424 (the engine ended) |
| spill a RAM slot to the folder (`slot_write_file`) | :1054-1089 | :1128 (past `SAGUARO_DS4_SLOT_CAP` / `_RAM_GB`), :3434 (the engine's end writes every RAM slot) |
| restore a conversation (`slot_take`) | :1152-1227 | :1601 (the same switch, right after the park) |
| a shared start kept / taken (`prefix_keep` / `prefix_take`) | :1261-1311 | :1618, the read's keep points |

`slot_put` (:1093-1143) reads the state's picture marks, makes a buffer
(`std::make_shared<std::vector<uint8_t>>()`, :1101 - empty, so the fill below is its first and only
allocation of the run for this park), calls `Model::slot_save` (:1103), drops superseded states of
the same conversation, pushes the slot, and while the RAM count is over either cap spills the least
recently used slot to the folder (:1119-1129). The serve loop goes on to `slot_take` (:1601) with
the park fully finished: the note it prints (:1133, "saved a N-token conversation (X GB in RAM in
T s)") is timed around all of it.

**What a park copies** (`Impl::slot_save`, `src/ds4/ds4_model.cu:11578-11695`; its size is
`Impl::slot_bytes`, :11569-11576):

- the header: the slot magic, `slot_identity()`, the position, the conversation's tokens (4 B a
  token), the pictures' marks (start, hash, len - no pixels, no rows);
- **every layer's window ring** - `g.win * win_rb()` bytes a layer, from the device (:11633), and
  the **compressors' partial groups** - `2 * ratio * hd * 4` bytes a compressor layer, two device
  reads (:11642-11643); for a tensor-parallel group the lead's copy is saved (`slot_load` writes it
  back into every member);
- **each KV source's compressed KV and index keys up to the position** - `pos / ratio` rows of
  `ckv_rb() + ik_rb()` bytes, two device reads a source (:11663-11664); this is the term that grows
  with the conversation, and it is the bulk of a long chat's slot;
- the **checkpoints / restore points** (the three roles plus the marks): their rings and partial
  groups, already in host RAM, memcpy'd in (:11670-11687);
- the end magic.

**Where it allocates**: `out.assign(slot_bytes(pics.size()), 0)` (:11601) - the park's whole byte
count, freshly allocated *and zero-filled* on every park (the zero-fill is dead: every byte is
written after it), on top of `slot_put`'s empty `shared_ptr<vector>` (:1101). A spill adds the
folder's `.tmp` stream (:1067) and `slot_take` on a file slot reads the whole `.bin` into a fresh
`std::vector<uint8_t>` (:1180-1191 in ds4_main.cpp), so the restore path allocates too - the plan's
"a restore under memory pressure can fail mid-way".

**How long it holds the serve thread** (from the code, since there is no GPU here to time):

1. every device's in-flight work: `cudaStreamSynchronize(d.st)` a device, in a loop
   (:11623-11626) - the decode rounds still queued on every card drain first;
2. the device->host reads above, all of them **blocking** `cudaMemcpy`s (:11633, :11642-11643,
   :11663-11664): the serve thread stops for the whole PCIe transfer of the rings, the partial
   groups and every source's rows;
3. the checkpoint memcpys (:11670-11687);
4. for a slot past either RAM cap, the spill: the buffer written through a `.tmp` file and renamed
   (:1066-1082) and the folder trimmed (:1086) before `slot_put` returns.

Nothing else moves meanwhile: the loop is one thread, and the park sits inside `prompt_begin`
(:1579) *before* the next conversation's read starts, or between two decode rounds of the parallel
scheduler (:2804). A restore is the same shape in reverse (`Impl::slot_load`, :11697: per-device
:11777-11780, blocking host->device copies :11799, :11819-11820, :11849-11853, plus its own
`toks_in` vector :11743).

**What is already right** (so, per the plan's note, is *not* redone here): the RAM slots sit under
`SAGUARO_DS4_SLOT_RAM_GB` with an LRU spill (:889-901, :1119-1129), the parked bytes are published
for the Monitor (`slot_publish` -> `Model::set_parked_bytes`, :1002), the folder is capped
(`SAGUARO_DS4_SLOT_GB`, `slot_trim` :1033), a conversation that continues the state is reused in
place with no copy at all (item 12), and under `--parallel` every conversation has its *own* rings,
partial groups and KV rows (`alloc_seqs`, :10377 - "each its own rings, partial groups and KV";
`seq_point` :11211 swaps the pointers a bound conversation reads), which is what makes a park of one
conversation overlappable with another's decode at all.

**The two facts the change has to respect**:

- *the device bytes a queued copy reads*: `slot_load`, `reset` (:11240), `restore` (:11379) and
  `rewind` (:11420) all write the bound conversation's rings, groups and rows, and in solo mode
  (`--parallel` off, `sqs` empty) every conversation shares them - so a copy queued by a park must
  land before any of those runs for that conversation. Elastic room is the exception that already
  agrees: `seq_release` synchronises every device (:11176-11179) before it unmaps rows.
- *the host bytes a queued copy writes*: pinned host memory a `cudaMemcpyAsync` may still write is
  never handed to another park, never `cudaFreeHost`-ed, never unregistered, until the copy is
  reported done. See "The host-memory rule" below (step 4).
