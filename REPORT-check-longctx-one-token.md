# REPORT-check-longctx-one-token.md - issue #4's 1-token-at-long-prompt check (1.3.10-beta.2)

Base: saguaro/q1-check-longctx-one-token off saguaro/q1-int-1310b (VERSION 1.3.10-beta.2). Plan:
PLAN-check-longctx-one-token.md. Result: the reporter's shape is identified, its main cause is already
fixed in the base (1.3.5's batch-admit-fallback), the two paths that still ended an answer at 1 token with
no word are fixed (the server now ends the unmarked admission refusal visibly; the SAGUARO_SLOT_TAKEOVER
handoff classifies its memory refusals as the serial copy's does), and the off-card test module for the
contract passes (15 tests). No GPU of any kind was touched: no CUDA/HIP test binaries, no engine run, no
nvidia-smi; the engine change is syntax-checked only (g++ -fsyntax-only, rc 0); every test below is
CPU-only, run one module at a time with the install's venv python (/opt/llm/saguaro/.venv/bin/python) and
CUDA_VISIBLE_DEVICES empty. Work stayed inside this worktree; scratch under scratch/ (gitignored); relative
paths only; no sub-agents; named-path commits, no attribution lines.

## Verdict on the reporter's case

The reporter (2x P40, Qwen4 Q8_0, Saguaro 1.3.4, `--parallel 8`, `--max-context 1048576`; answers normal at
361-32K prompt tokens, exactly 1 token at 64K, 256K and 1M = 1,005,791) was cut, not stopped: with
`--parallel N` every request is admitted through a batch slot (BGEN), and the engine's BGEN is rewritten to
`GEN 1` (engines/qfn/src/program/generate.cpp:24368-24372 - `admit_max_new = mn; ... line = "GEN 1" ...`): the
main context reads the whole prompt and makes the first token, then the conversation is copied into the
slot (`copy_to_slot`, generate.cpp:18215). A 64K-1M-token conversation does not fit the slot's memory
(the per-card slot budget SAGUARO_ELASTIC_SLOTS_MIB, default 1024 MiB, plus what the expert cache gives;
generate.cpp:18111-18125 - the three refusals: "no RAM is left to pin ...", "no VRAM is left for ...",
"elastic slots: the slot budget (SAGUARO_ELASTIC_SLOTS_MIB) has no room ..."), the copy fails, and in 1.3.4
**every** refusal except "no RAM is left" was an unmarked `BADM <slot> 0` (v1.3.4 generate.cpp:26421:
`adm_ram ? " ram" : ""`), which the 1.3.4 server answered by returning the one token already made and
finishing (v1.3.4 serve/qfn_engine.py:2462-2463: `if not cont: return`) - the client sees a 1-token answer
with finish_reason "length", i.e. max tokens, and nothing anywhere says otherwise but the engine's stderr
("saguaro serve: batch admission failed: <reason>" -> the engine log). The 32K-and-below answers worked
because the slot's fit succeeded at that size. This is the same bug the 1.3.5 commit messages quote from
Paul's P40 run ("batch admission failed: elastic slots: the slot budget (SAGUARO_ELASTIC_SLOTS_MIB) has no
room for 167634 cells in slot 0", then "done: 1 tokens in 4 s (length)" - commit c8e8bd904e / merge
45f44c8361); the reporter's 64K threshold and 8 slots say their effective budget/give was smaller than
Paul's - the engine log names their exact refusal (below, what to ask for).

The server-side clamp was never the cause: at 1,005,791 prompt tokens prepare()'s room is
1,048,576 - 8 - 1,005,791 = 42,777 (serve/server.py:7088-7100), far above 1, and identical in v1.3.4
(v1.3.4 serve/server.py:6525-6537).

## The check: every place that can end an answer after 1 token at a long prompt

Current line numbers (HEAD, after this run's fix). "Reports" = what the client's finish_reason becomes.

1. **max_tokens clamp to the room left** - serve/server.py:7088-7100 (prepare). `room = ctx - CTX_SLACK -
   len(ids)`; room < 1 -> ContextOverflow 400 ("leaves no room to answer"); max_new > room -> 400 (or,
   with --fit-max-tokens, `max(1, room)`, server.py:7100 - the only `max(1, ...)` in the clamp, and it
   needs room <= 0, which the room < 1 branch above already refused). Identical in v1.3.4. Not a 1-token
   path; 400s say their sizes.
2. **CTX_SLACK** - serve/server.py:294 (= 8), the mirror of the engine's `+ 8` margin. Not a path.
3. **The engine's admission room checks** - generate.cpp:21291 (batch admission: `n + max_new + 8 >
   o.max_context` -> BRE "the prompt and max_new exceed the context"), generate.cpp:25037-25041 (GEN:
   ERR), generate.cpp:22150 (fast lane: refused the queued way -> the same refusal). The server mirrors
   the check (item 1), so these only fire when the server's ctx and the engine's diverge (a failed start's
   known_ctx fallback, server.py:7085); a divergence ends the request on the engine's ERR/BRE - visible
   (serve/qfn_engine.py:366-375 engine_refusal -> ValueError; 400/503 by the text).
4. **The answer-room cap, server side** - serve/server.py:8165-8166 (segments): per engine call
   `room = engine.max_context - CTX_SLACK - len(seg["prompt"])`, `attempts(seg["prompt"], max(1, min(max_new
   - n, room)))`. The `max(1, ...)` would send max_new=1 if room <= 0 - but the engine's own admission
   check (item 3) refuses `n + 1 + 8 > ctx` first, i.e. exactly when room <= 0, with a visible BRE. The
   first segment's room was already checked by prepare (item 1); later segments only grow on continuations
   (blocked calls, thinking restarts), re-checked here. Not a silent 1-token path.
5. **The answer-room cap, engine side** - generate.cpp:18767 and 18859-18860: a slot's decode ends with
   finish "length" when `sl.p + 2 > o.max_context` (the next position would leave the context). With the
   server's clamp (item 1) a request never reaches it; it is the backstop, and "length" is its honest word
   (the same as reaching max_tokens). Same in v1.3.4 (v1.3.4 generate.cpp:16494/16888/16983/17259).
6. **The BGEN -> GEN 1 admission's own end** - generate.cpp:28721-28722: the slot takes the conversation
   only when `produced_n == 1 && admit_max_new > 1 && finish == "length" && live.size() == p`; otherwise
   `BADM <slot> 0` (generate.cpp:29004-29006) and the request ends with the tokens made so far. The
   endings: (a) first token EOS -> DONE "stop" -> the answer ends as the model's word, finish "stop"
   (server.py:8478-8481 maps the engine's stop; legitimate); (b) `admit_max_new == 1` -> the request asked
   for exactly that token (legitimate); (c) a memory refusal -> BADM 0 ram/solo since 1.3.5 (item 7);
   (d) **any other refusal (a device failure, an unclassified copy failure) -> unmarked BADM 0 -> the
   request ended with its 1 token and finish "length", saying nothing** - the residual 1.3.4 shape, FIXED
   here (item 9); (e) `produced_n == 0` (the read made no token; the engine's own stderr says so,
   generate.cpp:28694-28700) -> 0 tokens, finish "length", silent - FIXED here too (the raise covers
   len(out) == 0 < max_new).
7. **K/V growth refusals at the admission** (the reporter's cause) - the slot's fit inside copy_to_slot /
   slot_admit_fit (generate.cpp:18052-18135, 18215-18218) refuses with one of the three texts above;
   since 1.3.5 the serial copy classifies them (generate.cpp:28782-28793: "no RAM is left" -> `ram`,
   "no VRAM is left" / "the slot budget ... has no room" -> `solo`) and the server waits for a running
   request to end and tries a slot again, else fails honestly (serve/qfn_engine.py:2622-2631 ->
   _leave_slot, serve/qfn_engine.py:2811-2863: EngineOutOfRam / EngineOutOfVram 503s, or
   ContextTooLong 400 when the conversation cannot fit even alone, PLAN-room-wait-bound). The one-word
   log: "[saguaro] slot N could not hold this conversation (no RAM / no VRAM / no slot budget): it waits
   for one of M running requests to end" / "... fails: nothing else runs ...". In 1.3.4 only "ram" was
   marked (v1.3.4 generate.cpp:26421) and the server's ram leg went on in the solo session only when
   nothing else ran and more than one token was left (v1.3.4 serve/qfn_engine.py:2433-2452) - every other
   refusal was the silent 1-token end of item 6(d).
8. **K/V growth refusals during decode** - a decoding slot whose next window has no memory ends there:
   slot_grow_or_end (generate.cpp:18180-18212, "elastic slot %d ends at %lld tokens: ...") -> BDONE
   `vram` / `ram` -> serve/qfn_engine.py:2681-2685 raise_bad_finish (serve/qfn_engine.py:384-391) ->
   EngineOutOfVram / EngineOutOfRam, a retryable 503 (and the slot's state is whole - it stays a cache).
   The solo read's own fits (generate.cpp:25063-25077) answer ERR "no RAM is left ..." / "no VRAM is
   left ..." -> engine_refusal -> the same 503s. #879's nonfinite (DONE/BDONE `nonfinite`) ->
   EngineNonFinite, sent once more when nothing was produced, else finish "error" (server.py:8496-8515).
   All visible; same in 1.3.4 (raise_bad_finish predates it). The Metal-only `window_kv_room` clamp
   (generate.cpp:25042-25059, `max_new = room - n - 8` under SAGUARO_GPU_METAL) does not apply to the
   reporter's P40s (CUDA); where it does apply it shortens the answer with a stderr line and refuses when
   the prompt itself does not fit - visible by design.
9. **The unmarked admission refusal's end** - FIXED here (below): serve/qfn_engine.py:2634-2647.
10. **Thinking-budget closes** - the engine does not parse the `think_budget=` / `think_end=` keys at
    all (no hit in engines/qfn/src or include; the GEN/BGEN key parser, generate.cpp:24852-24900, has no
    such key), so on QFN/Qwen4 the budget is enforced server-side only: _sliced's soft close
    (serve/server.py:7546, 7647-7655, 7708-7727) ends the reasoning at the first sentence/line end past
    the soft budget and the answer continues in the same request ("thinking reached its budget ...:
    closed ... answering", server.py:7720); the engine's own close never fires here. A close never ends
    an answer at 1 token - it appends the end-of-thinking token(s) and goes on (server.py:7714-7727);
    `lowered_think_budget` (server.py:7868-7888, Qwen4's reserve_answer) keeps room for the answer inside
    max_new. Observation, not a 1-token path: a reasoning that never reaches a sentence/line end is never
    soft-closed on QFN and runs to max_new (the hard `_think_hard` close is Inkling 2's, server.py:7547).
11. **Stop handling** - the client's stop strings (serve/server.py:7964-7967, 8652: finish "stop" with
    `stop_sequence`) and the model's own stop/EOS tokens (server.py:8313-8314, 8255-8266 with the
    thinking-quote rules): finish "stop", the answer's text stands. Visible by definition; not a cut.
12. **The loop guard** - serve/loop_guard.py behind serve/server.py:8134-8138: a persisted loop ends the
    answer with LOOP_STOP -> finish "stop" and, when nothing was answered, the note "(The answer was
    stopped: the model kept repeating itself.)" (server.py:8204-8219, 990-993); a kept-going answer says
    its own line (_loop_noted). Visible by design; it never ends an answer at 1 token silently.
13. **The slot-admit path's BRA 0** (SAGUARO_SLOT_ADMIT, not the reporter's default path): a queued
    admission that never starts answers `BRA <slot> 0 <why>`; `nonfinite` raises EngineNonFinite
    (serve/qfn_engine.py:2590-2591), `ram`/`solo` take the wait-and-retry route (2592-2598), a stopped
    read's `kept=` is booked (2599-2602). An unmarked `BRA 0 stop/cancel` (generate.cpp:18155,
    fast_lane.hpp's read_end maps only ram/vram/length) ends with 0 tokens - but those whys only arise
    from a BSTOP, i.e. a cancel the server set, and run() then reports finish "cancel" (server.py:8039-8041,
    8482-8483). Checked, not changed: 0-token, cancel-shaped, behind a non-default switch.

## What changed between 1.3.4 and 1.3.10-beta.2

- **1.3.5, batch-admit-fallback** (c8e8bd904e engine half + the server/setup halves, merged 45f44c8361;
  in v1.3.5..v1.3.10-beta.2): the serial copy's memory refusals are classified - "no RAM is left" keeps
  the `ram` marker, "no VRAM is left" and the slot-budget refusal gained `solo` - and the server's
  handling grew from the 1.3.4 ram-only solo leg (v1.3.4 serve/qfn_engine.py:2433-2452) to the
  wait-for-room / try-a-slot-again / honest-503 route (PLAN-solo-loop-removal step 4 retired the solo
  leg: serve/qfn_engine.py:2622-2631, 2811-2863). The setup grew the one-card check
  (saguaro.py:11290-11315, qfn_parallel_slot_check: `--parallel N` refused on ONE card when the context's
  K/V outgrows the slot budget - skipped for the reporter's two cards, n_cards != 1). This is the fix for
  the reporter's main cause; it is in the base.
- **PLAN-solo-loop-removal step 3/4** (since 1.3.5): the engine's solo decode loop is gone (GEN > 1 is
  refused, generate.cpp:24800-24805); every request goes to a slot from its first token, so the admission
  handoff (item 6) is the only way a batch request starts - which is why the unmarked BADM 0 mattered.
- **PLAN-slot-takeover-stall** (1.3.5, SAGUARO_SLOT_TAKEOVER default off): the handoff can run off the
  serve thread; its fit/save refusals marked only `ram` at the merge (REPORT-int-135d's open question) -
  closed here (item 6's fix, engine half).
- **P124e round 9** (generate.cpp:28694-28700): a 0-token "length" end says itself on the engine's
  stderr ("the request ends with no tokens and no reason: ...") - the engine-side half of item 6(e)'s
  visibility; the server-side half is this run's fix.
- The prepare()/segments() clamps, CTX_SLACK, the engine's +8 margins, the loop guard, the stop handling
  and raise_bad_finish's three finishes are unchanged between the two versions (v1.3.4
  serve/server.py:6525-6537 == current; v1.3.4 generate.cpp:18734/22157 == current 21291/25037).

## The fix (this run)

Two paths still ended an answer at 1 token with no word in 1.3.10-beta.2; both are fixed:

1. **serve/qfn_engine.py:2634-2647 (generate_batched)** - an unmarked `BADM 0` whose DONE said "length",
   with the request wanting more tokens (`len(out) < max_new`) and no cancel, now ends the request on a
   ValueError naming the cut: "this request ended after N of M tokens, not at its token limit: the
   engine's batch slot took the conversation neither - a refusal that is not memory (the engine's log
   says which)". run()'s ValueError branch (serve/server.py:8496-8527) records it as finish "error" (its
   #827 branch: "not length - the raise says an error ended it"), logs "[saguaro] the engine reported an
   error: ...", the stream ends on the error event (StreamJob._run, server.py:9024-9025) and the turn
   record carries it. The first token stands (it went out), the slot is freed (the finally block), and
   the request never waits or retries - only the memory markers do (the scope pin's point kept). The
   legitimate ends stand: a request that asked for exactly that one token, an engine DONE of "stop" (the
   model's end of turn) or "cancel", and the BYIELD-way retry. The 0-token shape (item 6(e)) is covered
   by the same raise.
2. **engines/qfn/src/program/generate.cpp:28760-28777 (the BADM site)** - the SAGUARO_SLOT_TAKEOVER
   handoff's slot_admit_fit / takeover_save refusals classify as the serial copy's does: "no RAM is
   left" stays `ram`, "no VRAM is left" and the slot-budget refusal join `solo`, so with the switch on a
   memory refusal reaches the same wait / retry / honest 503 instead of the silent end. The landing's
   restore failure (generate.cpp:19715) stays unmarked - a device failure, which the server now ends
   visibly (fix 1). The declaration comment (generate.cpp:28740-28742) and the BADM site's comment
   (29000-29005) say so.

Files: serve/qfn_engine.py (the file's own source - the generator rule is moot since 3b064de7d deleted
engines/qfn/serve and tools/saguaro/extract_qfn_engine.py; the task prompt's extract rule cannot apply,
there is nothing to extract), engines/qfn/src/program/generate.cpp, serve/test_batch_admit_fallback.py.
Commits: 591cc164bf (the fix + tests), 2f36247bfa (the BADM site's comment, re-checked after).

## Tests run and their results

- `CUDA_VISIBLE_DEVICES= /opt/llm/saguaro/.venv/bin/python -m unittest serve.test_batch_admit_fallback -v`
  - **Ran 15 tests, OK** (the module the fix names; the plan names no module, this is the fake-engine
  module for this contract; run one at a time). Re-run after the comment-only commit: 15 OK. The five
  new/rewritten: the unmarked refusal's new contract (a ValueError naming "1 of 8 tokens" / "not at its
  token limit", not an EngineOutOfVram - no wait, no retry, exactly one BGEN, every slot free), the
  1-token request's legitimate end (no raise, finish "length"), the end-of-turn first token (no raise,
  finish "stop"), the takeover classification's source pin (the two `se.` classification lines, count 2),
  and the fake engine's new `--fin`. The module's standing pins reproduce: the honest ram/solo failures
  with nothing running, the wait-and-retry across two admissions, the cancel while waiting, the several-
  without-room pair, the engine's serial markers, the setup's one-card check (5).
- `g++ -std=c++20 -fsyntax-only -w -DSTRATA_VERSION='"1.3.10-beta.2"' -I engines/qfn/include -I
  /usr/local/cuda/include engines/qfn/src/program/generate.cpp` - **rc 0** (the house's syntax-check
  shape; a build, never a run - no nvcc link, no card).
- `ast.parse` on serve/qfn_engine.py and serve/test_batch_admit_fallback.py - OK; `import serve.qfn_engine,
  serve.server` - OK.
- The other test fakes that speak BADM were checked by source, not run (the plan names no module beyond
  the fix's own): serve/test_qfn_read_beats.py's unmarked BADM 0 asks max_tokens=1 (len(out) >= max_new -
  the new raise cannot fire), serve/test_qwen4_yield.py's is a DONE "cancel" (the raise requires "length"),
  and serve/test_lone_in_main.py, test_priority.py, test_qfn_batch_stats.py, test_qfn_control_cancel.py,
  test_qfn_finish_slot.py, test_qfn_turn_reuse.py, test_room_wait_bound.py, test_slot_solo.py say `BADM
  <slot> 1` or the `ram`/`solo` markers - none reaches the new raise.
- scratch/: the three v1.3.4 extractions the comparison read (server_v134.py, qfn_engine_v134.py,
  generate_v134.cpp) - gitignored working files.

## GPU tests owed to the manager (none run here)

1. The full CUDA build of the engine (the takeover-classification edit is in the serve loop; only
   -fsyntax-only was run) - ahead of everything else, as 1.3.10-beta.2's standing list already had the
   never-compiled merged generate.cpp.
2. The real-engine witness of the fix: a long-prompt request whose slot admission is refused for memory
   (a 2x P40 rig with `--parallel 8 --max-context 1048576` and a >= 64K prompt, or a small
   SAGUARO_ELASTIC_SLOTS_MIB to force it) must now answer with the wait/retry line and either a completed
   answer or the 503 naming the refusal - never a 1-token "length".
3. The unmarked-refusal shape (a device refusal) is pinned off-card only; inducing one on a card is not
   practical - the manager may skip it deliberately.
4. With SAGUARO_SLOT_TAKEOVER=1 (the switch stays off until its card run): a memory refusal during the
   handoff must reach the server's wait/retry route with the `solo` marker.
5. 1.3.10-beta.2's standing card list (REPORT-int-1310b.md) is unchanged by this run.

## What to ask the reporter for (their 1.3.4 run)

The exact request: the chat/completions body of one 1-token answer (its `max_tokens` /
`max_completion_tokens` and `stream`), the prompt's token count, and the start command / config (the
`--parallel 8 --max-context 1048576` line, the model, and whether SAGUARO_ELASTIC_SLOTS,
SAGUARO_ELASTIC_SLOTS_MIB, SAGUARO_ELASTIC_SLOTS_GIVE, SAGUARO_KV_GROW are set in its env).
The log lines:
- the **engine log** (the engine's own log file, where its stderr goes) around the 1-token answer's time:
  the line `saguaro serve: batch admission failed: <reason>` - this names their exact refusal (slot
  budget / no VRAM / no RAM / a device failure) and is the one piece 1.3.4 kept but never showed the
  client;
- the **server console log**: `[saguaro] done: 1 tokens in N s (R.R tok/s) (length, cancel=False)`
  (serve/server.py:8625-8626);
- the engine's start lines: the `INFO batch_slots=... kv_bytes_token=...` and `READY <ctx>` lines (the
  context and the per-token K/V size their 1M conversation needs per slot);
- the client's finish_reason for the 1-token answer (confirming "length", not "stop" - if it was "stop",
  the model ended its own turn and none of this applies).
On 1.3.10-beta.2 + this fix the same event says itself: a memory refusal prints "[saguaro] slot N could
not hold this conversation (...): it waits for one of M running requests to end" (or "... fails: nothing
else runs ...") and ends on the retry or a 503 naming the refusal; a device refusal ends the stream on
"this request ended after 1 of M tokens, not at its token limit: ...".

## Open questions

1. The QFN engine ignores the `think_budget=` / `think_end=` sampling keys (item 10): on QFN/Qwen4 the
   thinking budget is the server's soft close only, and a reasoning with no sentence/line end never
   closes early. Whether the engine should close at the hard budget (as upstream's does) is a question
   for the engine's owners - not a 1-token path, but the plan named the site.
2. The setup's one-card slot-budget check (saguaro.py:11290) skips multi-card rigs - the reporter's 2x
   P40 shape is exactly where it does not fire. A multi-card variant (the per-card budget against the
   context's per-card K/V share) would catch their config at setup instead of runtime; left to the
   manager (it changes what setup refuses).
3. The unmarked BADM 0 still ends the request (no retry) - deliberate (the 1.3.5 scoping: a poisoned
   context fails the slot path too), now visibly. If card runs show device refusals are transient and
   worth a retry, that is a follow-up.
4. The takeover landing's restore failure (generate.cpp:19715) stays unmarked by design (a device
   failure; the server ends it visibly). With SAGUARO_SLOT_TAKEOVER on, its card run should confirm the
   BADM markers the landing and the handoff send.
5. This report is the known tidy artefact the next integration drops (the house rule); the PLAN file is
   left uncommitted per the task's instruction pattern.