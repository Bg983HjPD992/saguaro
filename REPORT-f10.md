# REPORT-f10 - F10 parallel restores on the QFN engine (Qwen4-35B-A3B)

Base: saguaro/release/1.3.0 (991ae1136). Plan: PLAN-f10-parallel-restores.md (re-briefed 12-04: the q36 runtime
driver is removed in 1.3.0, so the QFN half only - the compiled engine's restore path and its serve tool).

Measured baseline (the plan, 12-04): on 4 T4 with 8 agents returning after a restart, QFN's reload phase
(tools/parity_load.py, logs/parity/qfn-ref-1204-1323 summary.json) serialized 6 restores: first tokens 26 -> 288 s,
all 4 cards under 10 % for 249 of 368 s. Every returning conversation's session file was read one behind the
serve loop's work, on the serve thread.

What F10 is now, in three commits:
- ed1e2e978  the folder's reader pool: SessionDir::submit_fetch / take_fetch_job / fetch_loop / prefetch_ids,
  FetchJob, Options::fetch_threads (0: the old inline fetch, unchanged), and the CPU tests (session_dir_test).
- 0ab190777  the wiring in the serve loop (engines/qfn/src/program/generate.cpp): the stdin reader pre-reads each
  returning text request's file on the pool; the request's fetch site takes its job and waits only on its own read;
  fetch_threads = min(4, --batch), 4 with --batch off.
- 7d4be4cae  tools/qwen4/restore_check.py gets the "many" item (six conversations saved, the engine restarted, all
  six resumed at once: each one's restore time, the cards' idle seconds, and a ratio that fails on serialized reads).

No GPU runs were made (owner rule). Everything below that was measured was measured on the CPU tests; the card
commands for the manager are at the end.

## How QFN's restore path is built (the port reference)

A parked conversation is a SavedConversation: its token ids, its K/V (as views into its session file or as owned
buffers for an appending log), its checkpoints. Three places hold one:

1. The conversation cache (ConversationCache, generate.cpp:11200): the conversations still in RAM. The park policy
   releases the least useful ones when RAM or the slot count wants them back (pk::release, generate.cpp:20164) -
   each released conversation is handed to the session folder, written behind the engine's back (the writer thread,
   after write_delay), and lives on in the writer's queue until its file lands or it is taken back.
2. The session folder (SessionDir, --session-dir): one session file per conversation, bound to this runtime's
   identity (model + resolved config fingerprints). A returning request's prompt is matched against the folder's
   files and the writer's queued images by longest common prefix of ids (+ the steering mode, + picture keys).
3. The GPU: the restored image is uploaded by conversation_snapshot_restore (generate.cpp:20998-21005) - and the
   wait for that upload is the narrowed one (PLAN-p125k's narrow_sync, conversation_copy.hpp:312, included at
   generate.cpp:51; the copies run on a private stream per device, generate.cpp:16865-16874). The upload was
   already off the critical path's worst waits; what serialized was the disk read.

The read itself is SessionDir::fetch (session_dir.cpp:795) - called by the serve loop at the fetch site
(generate.cpp:21516, `if (sdir && o.prompt_cache > 0)`): take the folder's preloaded images into the cache, ask
the cache what it holds (held_best), then fetch(ids32, req_imgs, want_cvec, beat = max(resume, slot_tokens,
held_best.tokens)). fetch is fetch_run's thin wrapper (session_dir.cpp:811): under the folder's lock it picks the
file that continues the prompt furthest while beating `beat`, waits out a preload or a running write of that file,
takes an evicted-but-unwritten conversation back from the writer's queue when that beats the files (in_ram), and
reads the winner with read_file (mmap or the appending log; a RAM refusal is transient - the file is kept, the
request goes down the plain prompt path). What comes back is used at generate.cpp:21593:
`if (fetched && from_disk > max(resume, slot_tokens, parked.tokens))` - straight to the cards (incoming_src
"disk"/"ram"); an image taken back from the writer and not used goes into the cache (generate.cpp:21610).

The serve thread did all of that inline: for 6 returning conversations, read 1, upload, read 2, upload, ... - the
cards idle between reads (the 249-of-368 s above), and every request behind a restore waited behind it.

## What F10 changed (what was ported, and what was new)

The design is QFN's own, extended - nothing was invented that QFN already answered:

- The match and the bytes are QFN's: the pool runs fetch_run (session_dir.cpp:811) - fetch()'s own body - so a
  pre-read uses the same match, the same entry states, the same read_file, the same RAM deferral. The FetchJob
  header comment (session_dir.hpp:50-54) states the contract: "a pre-read changes when the disk work happens,
  never what comes back."
- The queue is the serve loop's line protocol: prefetch_ids (session_dir.cpp:741) parses the engine's own
  "GEN <max_new> [key=value ...] <ids>" / "BGEN <slot> ..." lines - the same parsing the serve loop does (cvec
  defaults to 1, as req_cvec does at generate.cpp:21031) - and a picture request (GENI/BGENI) is never pre-read
  (its embeddings' file is not on the line).
- The trigger is QFN's stdin reader (generate.cpp:13448): the thread that reads the request lines already runs
  beside the serve loop, and PLAN-vision-fast-start review 4 established the pattern this uses - the reader
  recognises a line itself and hands it over atomically instead of queueing it (the VLEND precedent at
  generate.cpp:13451-13468). Each text line's file is now queued on the pool there (generate.cpp:13469-13486),
  so 6 returning requests' files read together while the serve loop is still on the first one.
- The take is at the fetch site (generate.cpp:21520-21543): take_fetch_job(ids32, want_cvec) - text requests
  only (req_imgs empty); a settled job comes back ready, a pending one is claimed and waited on; nullptr (no job
  for these ids, or a picture request) and a job settled with no image (dropped before a reader reached it, or
  its read deferred for RAM) both fall back to the inline fetch, exactly as before.

Why the restored state is fetch()'s, bit for bit:

- ids + cvec: take_fetch_job matches on the exact token vector and steering mode (session_dir.cpp:671), the same
  two the fetch site passes to fetch(). req_cvec (generate.cpp:21031/21071) and prefetch_ids' cvec parse the
  same line the same way, so the job's cvec is want_cvec whenever the control vector is loaded (want_cvec,
  generate.cpp:21326, is req_cvec != 0 then) - and a miss is only ever a fallback to the inline read, never a
  wrong image.
- pictures: the pool reads with empty image keys (session_dir.cpp:720) and only text lines are pre-read, so a
  job's match is the match fetch() would make for that text request.
- beat: the job is submitted with beat 0 (the reader cannot know what the slots and the cache hold) and reads the
  deepest file for those ids; fetch() reads the deepest file beating B. If any file beats B the deepest beats B
  too, so both read the same file; if none beats B, the job's image fails the fetch site's own depth check
  (generate.cpp:21593, `from_disk > max(resume, slot_tokens, parked.tokens)` - the same max as B, held_best being
  parked) exactly as fetch() returning nullopt would. An in_ram image the job took back and the request does not
  use goes into the cache (generate.cpp:21610) - never lost, as the inline path's would be.
- entry states, the preload wait, the running-write wait, the RAM deferral: fetch_run's, untouched (it is fetch's
  body - one implementation, two callers: "request" and "prefetch", session_dir.cpp:720/802).

Lifetime (the part QFN's own comments demanded): the stdin reader is detached and may sit in read(2) past QUIT
while main returns and the process exits, so "what it touches is shared with it, never main's locals"
(generate.cpp:13385-13389). The folder is therefore a shared_ptr (generate.cpp:11204-11207), handed to the
reader's StdinShared under st->mu once the folder exists (generate.cpp:17017-17024 - the reader reads sdir and
the prefetch switch under that same lock, so it never sees the switch on with a null folder), copied by the
reader under mu and submitted off the copy (never two locks held at once: submit_fetch takes the folder's own).
At the shutdown (generate.cpp:25663-25671, before the exit save's begin_exit at 25680) the switch goes off and
the reader's copy is cleared first, so the serve thread is the folder's only owner from there: its reader pool is
joined by the destructor on the serve thread, never on the detached reader past main. An engine that leaves by an
error path before the shutdown block keeps the old behaviour - the process is ending, and the reader's references
die with it.

fetch_threads (generate.cpp:17013): min(4, --batch) in batch mode (a request per slot), 4 with --batch off (the
serve loop is then sequential, but queued single requests still read ahead). Options::fetch_threads 0 keeps the
old inline fetch for the tests and for any caller that wants none (session_dir.hpp:110-112).

Server side: nothing to port. The contract is engine-internal (the server sends the same GEN/BGEN lines it always
did); server.py already parses the engine's ctx_source= and sess_event= lines, and the pool's reads surface as
the folder's existing "read" events (sess_why=prefetch instead of request - the formatter's "reading N-token
conversation back from disk" line covers both). serve/qfn_engine.py is generated from engines/qfn/serve/server.py
(tools/saguaro/extract_qfn_engine.py); server.py is unchanged, so there is nothing to re-extract.

## The "many" item (tools/qwen4/restore_check.py, commit 7d4be4cae)

--many conversations (default 6, each a.long - k*997 tokens so every one carries its own prompt length and saved
token count), built one at a time on the engine's slots with --conversation-cache-mib 0 (a displaced one goes
straight to --session-dir, as the "beside" item's A and B do), then the engine is restarted and all six next turns
are sent at once - the F10 reload scenario. Reported per conversation: ctx source, the time to its context line
(attributed by ctx_prompt), its first token (BT lines), and its read's time and kind (the folder's
sess_event=read ... sess_why=prefetch|request events, attributed by sess_tokens); plus the cards' idle seconds
(nvidia-smi, every card under 10 %, one sample per second) over the window from the first send to the last
context line, and the ratio window/total-read-time. PASS: all six resumed from disk (ctx_source=disk, each
attributed) and the ratio under --many-ratio (default 0.75): with 4 readers and 6 files the reads land in ~2
waves (ratio ~0.4-0.5 plus the uploads' share), serialized reads give ~1.0 - so the old build fails the item by
design and the new one passes it only if the reads actually ran together. The six answers go into answers.json as
M<k>_next_disk_many, for --compare against the old build's run (the plan's "same tokens after restore as before").
A run against the pre-F10 engine still records the answers (it has no prefetch events: ratio ~1.0, item FAILs,
--compare still works) - that is the contrast.

## Verification (CPU only; no GPU runs)

- Build: `QFN_GGML_DIR` as the plan names it (/data/llm/maya/third_party/llama.cpp) no longer exists on this host
  (the host move); the same pin - 3cf03257f219afbe7334045ff7c6a06ac68c627d, third_party/ggml/VERSION.txt and
  tools/qfn/build.sh's comment - was fetched into the repo's own ignored location third_party/llama.cpp (local
  clone of /data/llm/llama.cpp at the pin; /opt's vendored copies are not readable from this session).
  `bash tools/qfn/build.sh build-f10` (CUDA 13.1, sm_75): QFN BUILD OK, build-f10/saguaro-qfn links, and
  `saguaro-qfn --version` answers strata 0.1.49.2. The only warnings in the build log are the pre-existing
  unused-symbol ones in the CUDA kernels; none in generate.cpp.
- CPU tests (build-f10): session_dir_test 112 checks passed (the pool's ordering, the caps, the claim/drop rules,
  prefetch_ids' parsing, the read_block hooks); conversation_cache_test 4841; conversation_file_test 241;
  session_save_reclaim_test 124; session_log_test 73; park_policy_test 76 - all passed.
- tools/check_hip_compat.py: pass. tools/check_pre75.py: pass (165 CUDA sources).
- tools/test_settings_doc.py: 5 of 6 pass; test_qwen4_engine_reads_are_documented errors on a file that no longer
  exists (engines/qfn/src/qwen35/q36_engine.cu, removed in 1.3.0 by d9fb15b53). Verified pre-existing: it fails
  identically with these changes stashed. F10 adds no setting and no SAGUARO_* key (fetch_threads is derived from
  --batch), so there is nothing for the settings doc to carry.
- The live QFN config the owner rule names (/opt/llm/saguaro/configs/Qwen3.8-Flash-Next-UD-Q4_K_XL.json) is not
  readable from this session (external directories are refused); no config change was needed - F10 reads no new
  key and the engine's defaults above are what the card commands below pass.

## The manager's card commands (4 x T4)

The engine is built: build-f10/saguaro-qfn (this tree, 0ab190777+). The model is the one tools/qwen4/kv_check.py
names; adjust the path to the box's.

```sh
# the new build: six conversations saved, the engine restarted, all six resumed at once
python3 tools/qwen4/restore_check.py \
  --model /opt/llm/models/Qwen4-35B-A3B-UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  --exe build-f10/saguaro-qfn --gpu 0,1,2,3 --parallel 8 --long 110000 \
  --engine-args '--split-gpus 4 --kv-resident 32768 --mtp 3' \
  --items many --work /data/llm/logs/restore-f10-new
# the contrast: the same on the pre-F10 engine (its reads serialize; the item fails on the ratio by design,
# and its answers are what --compare checks the new build against)
python3 tools/qwen4/restore_check.py \
  --model /opt/llm/models/Qwen4-35B-A3B-UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  --exe <pre-F10 build>/saguaro-qfn --gpu 0,1,2,3 --parallel 8 --long 110000 \
  --engine-args '--split-gpus 4 --kv-resident 32768 --mtp 3' \
  --items many --work /data/llm/logs/restore-f10-old
# the restored text is the same, every answer, first difference:
python3 tools/qwen4/restore_check.py --compare \
  /data/llm/logs/restore-f10-old/answers.json /data/llm/logs/restore-f10-new/answers.json
```

What a passing run reports, against the reference box's serialized numbers (first tokens 26 -> 288 s, cards under
10 % for 249 of 368 s): each M<k>'s to-ctx and ttft clustered instead of strung out over ~288 s, the ratio well
under 0.75, 6 of 6 reads with sess_why=prefetch, and the cards' idle seconds down to the reads' own wall time.
If the item fails on the ratio with 6 of 6 disk: check the engine log for `sess_why=request` reads (a job whose
ids never matched - the serve loop then read inline, correct but serialized) and the folder's read times against
--long (the ratio's denominator).