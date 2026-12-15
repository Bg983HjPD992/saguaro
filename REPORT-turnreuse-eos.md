# REPORT-turnreuse-eos.md - the reply that ends at the engine's EOS is remembered; the splice fires on it

PLAN-turnreuse-eos.md, base int-1310b (482bf006e0). The Mac's finding (ref/mac-note-0321.md line 15, "NOT
FIXED") confirmed from the code and fixed: `TurnReuse.remember` had exactly one caller - the decode loop's
BDONE branch - and the path a completed reply ordinarily takes (the consumer stops at the engine's EOS and
leaves; the generator's finally reads the BDONE behind it, #1869) never remembered, so the ring stayed empty
and the reply splice never fired (no "the engine's own" lines in any run). The record now moves into one
helper both ends call. Two tests added to the feature's module (red before the fix, green after). The splice
changes the rendered prompt - the exact tokens the engine generated instead of a re-render of the client's
spelling - which can change later answers; §5 says exactly when and how, so the manager can judge it. §6
quotes what QFN's own server did (the deleted engines/qfn/serve from git history, and the upstream Strata PRs
the port cites, fetched read-only with gh api). No GPU: nothing in this change compiles or runs on a card;
the optional live witness is listed in §10.

## 0. What changed

- serve/qfn_engine.py: the record moves into `StrataEngine._remember_turn` (qfn_engine.py:2386-2407) - the
  one helper both ends of a reply call, so they cannot drift. The decode loop's BDONE branch
  (qfn_engine.py:2707-2712) calls it exactly as before (same guards, same arguments); the finally's
  `bdone_in` path (qfn_engine.py:2733-2746) calls it too, where the consumer stopped at the stop token and
  `_bdone_after_eos` read the BDONE. A finish that says the engine dropped the slot's state (#879 nonfinite /
  no VRAM / no RAM) remembers nothing there, mirroring the decode loop (which raises before remembering);
  a cancelled request remembers nothing, as before.
- serve/test_qfn_turn_reuse.py: `FAKE_EOS`/`fake_eos` (the fake slot's answer ends on the engine's EOS,
  248046, with the BDONE behind it), `EosTok` (ByteTokenizer with the two turn-end tokens at the pack
  vocabulary's ids - 248044/248046, so the server's stop_ids and qfn_engine.py's EOS_IDS agree the way they
  do on a real pack), `_engine(script_src=...)`, and two tests in EngineRemembers (§4).
- This report (force-added past the shared info/exclude that names REPORT-*.md, the house way).
- Nothing else. No CHANGELOG/VERSION edit (the plan names none; the release step adds the note - the 1.3.6
  precedent for this feature is 9d229df8ab). No docs edit: the feature is code-documented (docs/ has no
  turn-reuse section; checked).

### Disclosure: the source file's own declaration (the task's "never edit by hand" clause)

The run's instructions said never to edit serve/qfn_engine.py by hand but to change
engines/qfn/serve/server.py and run tools/saguaro/extract_qfn_engine.py. Neither exists in this tree, and
never did under those roles: 3b064de7d9 ("QFN: serve/qfn_engine.py is the source; delete Strata's dead
server", an ancestor of HEAD, 2026-12-05) deleted engines/qfn/serve and tools/saguaro/extract_qfn_engine.py -
"the generated file is now edited directly" - and serve/qfn_engine.py:3 says "This file is the source: edit
it directly." The plan's fix can only be made in the declared source; that is what was done (two commits,
§7). The deleted engines/qfn/serve is still quotable from git history (§6) and was read there only.

## 1. The finding, confirmed from the code

1. `turn_reuse.remember` (qfn_engine.py:950) had exactly ONE production caller: the decode loop's
   `elif line.startswith("BDONE ")` branch, qfn_engine.py:2689-2701 pre-fix (the only other `.remember(`
   in serve/ is the definition and the tests).
2. The ordinary end of a completed reply is the engine's EOS, and the consumer stops there: server.py:8313
   `if t in self.stop_ids and not quoted:` -> `finish = "stop"` -> `break` (server.py:8339-8340). The EOS
   ids are in stop_ids (server.py:4262: <|im_end|> + <|endoftext|> + ...) and an EOS token is never
   "quoted" (quoted excludes eos_ids, server.py:8310/4322). The thinking-state variant ends the same way:
   server.py:8255-8266 - an EOS token in the reasoning ends the call when think_resume is None (a plain
   request's).
3. The break unwinds the generator chain deterministically, synchronously, on the request's thread:
   run()'s `finally: gen.close()` (server.py:8528-8531, "so a stop-token break can't leave the shared engine
   queue mid-drain") -> segments() -> attempts()'s `finally: sliced.close()` (server.py:8151-8152) ->
   _sliced's `finally: gen.close()` (server.py:7701-7702) -> generate()'s `yield from generate_batched`
   (qfn_engine.py:3067) -> GeneratorExit at generate_batched's suspended `yield t` (qfn_engine.py:2674).
4. generate_batched's finally then takes the #1869 path (qfn_engine.py:2722-2727 pre-fix):
   `if phase == "slot" and slot is not None and out and out[-1] in EOS_IDS and self.gen == born:` ->
   `_bdone_after_eos(slot)` (qfn_engine.py:2143-2160) reads the BDONE the engine printed right after the
   EOS -> `_apply_bdone` (the request's figures) -> `bdone_in = True`. NO remember call on this path - and
   the decode loop's remember is unreachable in this flow: the generator is closed at its `yield t` before
   it can read the BDONE line itself.
5. Consequence: the ring stays empty for any reply that ended at the engine's EOS, so `TurnReuse.ready()`
   (qfn_engine.py:976) is False on the next request and prepare's splice (server.py:6927-6939) never fires:
   no "[saguaro] the reply the client sent back is the engine's own" line (server.py:6937-6938). A reply CAN
   still be remembered when the consumer does not stop at EOS - max_new reached, the engine's BDONE arrives
   while the consumer keeps reading (the decode-loop path) - which is why the feature's tests passed: the
   module's FAKE writes "the slot writes 'B'..'E', never a stop".

The fix's shape follows from 4: the finally's bdone_in path is where the reply's completion is confirmed by
the engine (the BDONE) on the EOS-ended flow, so that is where the record is made - the same `out[gen0:]`
the decode loop records (the slot's held stream is that less the last token; the two paths' slot_held
updates already agreed on it, qfn_engine.py:2680 pre-fix vs :2750). Guards kept identical to the decode
loop's: `not cancel.is_set()`, a non-None `sampling["_turn"]`, the `_turn_hist` boundary for resumed calls,
and (finally side only, since it cannot raise) the finish check. The defensive `gen0 is not None` covers
the one edge where the finally runs before gen0 is set (a close during the admission's pending drain,
qfn_engine.py:2609-2612): gen=[] then, and remember() refuses an empty gen (qfn_engine.py:962).

## 2. The production log count - not run here (run constraint)

The plan asks to count "the engine's own" lines in mangonel's production log
(/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log). This run's constraints forbid reading, listing or
writing any path outside the worktree (/opt/llm named; such a command is refused AND ends the run), and no
copy of that log exists in the worktree (searched: the *.log files are test fixtures and bench results).
The count is left to the manager; the one-liner:

    grep -c "the reply the client sent back is the engine's own" /opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log

Expected 0 pre-fix on any run (the code path cannot print it - §1), matching mac-note-0321's "no 'the
engine's own' lines in any run" on the Mac. Post-fix, a multi-turn agent chat should produce one line from
its second turn on.

## 3. The fix (serve/qfn_engine.py)

- `_remember_turn(prompt, ids, out, gen0, sampling, cancel)` (qfn_engine.py:2386-2407): the record, moved
  out of the decode loop's BDONE branch verbatim (guards, `_turn_hist` boundary, `_gen_tail`,
  `list(out[gen0:]) if gen0 is not None else []`) into one helper, so both ends remember alike.
- The decode loop's BDONE branch (qfn_engine.py:2707-2712) now calls it - behaviour identical to before
  (the module's pre-existing tests pin that: the slot-answered and resumed-call tests pass unchanged).
- The finally's bdone_in path (qfn_engine.py:2733-2746): `f = bd.split(); self._apply_bdone(f)` (the same
  call as before), then - when the BDONE's finish does not say the engine dropped the slot's state
  (`len(f) < 4 or f[3] not in ("nonfinite", "vram", "ram")` - the decode loop raises on those before
  remembering) - `self._remember_turn(...)`. The consumer stopped at the stop token, the engine confirmed
  the reply done with this BDONE: the reply is complete and remembered by its tokens like any other.
- No new stdout surface, no new locks (remember takes turn_reuse's own lock; the finally's call is on the
  request's thread, before the slot-release code), no engine/protocol change. A record still does not
  survive a restart (forget(), qfn_engine.py:1346-1348: a new engine process holds nothing).

## 4. The unit test (serve/test_qfn_turn_reuse.py - the feature's module)

- `fake_eos(tokens=(66, 67, 68, 248046), finish="stop")` over `FAKE_EOS`: the same fake batch slot as the
  module's FAKE, but the answer ends on 248046 - the engine's EOS id, in qfn_engine.py's EOS_IDS
  (qfn_engine.py:707) and the server's stop_ids alike - with the BDONE right behind it (#1869's window).
- `EosTok`: ByteTokenizer with the two turn-end tokens at the pack vocabulary's ids (248044/248046;
  ByteTokenizer's own are 256+position, which no real pack has), `special_ids = {"eos": 248046}` so the
  service's eos_ids make an EOS token never "quoted". Text only.
- `test_a_reply_that_ends_at_the_stop_token_is_remembered_too` (the red one): the real StrataEngine behind
  the fake, the real Service.prepare/run through openai_chunks/openai_collect. Asserts, in order: the
  request ended "stop" and the finally read the BDONE (`engine.last["finish"] == "stop"` - the same BDONE
  the record is made from); the reply IS remembered (the ring ready - the fix's point); the record is the
  turn by its tokens (rec["ids"] == the prompt as sent, rec["gen"] == [65, 66, 67, 68, 248046] - every
  token the slot wrote, the EOS included, the admission's own token counted as the decode-loop path
  counts it); and the next request of the conversation splices (hits == 1; the spliced prompt starts with
  ids + gen - the engine's own tokens, in order). The run prints the line the production log is counted by:
  "[saguaro] the reply the client sent back is the engine's own: 320 tokens of its spelling set aside for
  the 5 the engine wrote".
- `test_a_reply_whose_bdone_says_nonfinite_is_not_remembered` (the guard's other side): the same flow with
  the slot's BDONE saying "nonfinite" - the figures take the BDONE (`engine.last["finish"] ==
  "nonfinite"`) and nothing is remembered, mirroring the decode loop (it raises there before remembering).
  (Trivially green pre-fix - remember never ran at all; it pins the guard the fix adds.)

## 5. When and how the splice changes the prompt - and the answers (for the manager to judge)

The fix makes the record exist for EOS-ended replies - the ordinary end of a completed reply. That switches
the splice ON for ordinary multi-turn agent chats: from a chat's second turn on, whenever the client sends
the reply back, the request's prompt can come back as the engine's own tokens instead of a re-render. This
was the feature's intent when it was ported (fdb5ff5945; the module's tests pinned it since bd1ca0e9b5) -
it just never fired in production, because the record was never made for the ordinary reply end. Exactly
when, and what it changes:

**When the splice fires** (all hold; every remembered turn is tried newest first, qfn_engine.py:990-1035):
1. the engine is QFN batch - only its requests carry sampling["_turn"] (server.py:6927-6930, 9885);
2. a completed, non-cancelled reply is remembered (the ring non-empty - now including EOS-ended replies);
3. the next request carries that reply back at the position right after the remembered history: the
   remembered request's messages are the new request's prefix and end exactly before the carried assistant
   message (qfn_engine.py:1005-1014) - the chat moved on, or the reply was edited away, and the record is
   passed over ("not the last turn" / "the history moved");
4. the prompt splits where the messages do: head (the template's render of the messages up to and
   including the carried reply, no generation prompt) is a proper prefix of the rendered prompt
   (qfn_engine.py:1022-1024);
5. the history's tokens are the remembered ones: prompt[:hist] == ids[:hist] (qfn_engine.py:1025-1027).
Anything else - no record, history moved, no assistant carried back, prompt does not split - gets the
request's own rendered prompt, exactly as before the feature (the /metrics missed counter says why).

**How the prompt changes when it fires**: out = ids + gen + prompt[hn:] (qfn_engine.py:1028) - the
remembered request's prompt tokens, then every token the engine generated for the reply (the trailing EOS
included), then the new turn's tokens after head. The fallback is the full re-render, whose reply span is
the template re-encoding of the client's re-spelled assistant message. The two differ EXACTLY over the
reply's token span - the history prefix and the new-turn suffix are token-identical by checks 3-5. Within
the span, the client's spelling (opencode: reasoning_content left out, a tool call's arguments in another
order; Hermes: the answer in its own wrapper, whitespace folded) becomes the engine's original tokens: the
reasoning as generated, the exact argument order, the exact bytes BPE chose (a model writes a word or a
number in pieces a re-encode would merge or split another way - strata_tokenizer.py:479-483).

**When answers change, and when they do not**:
- No change: (a) the splice does not fire (any check above fails) - the prompt as rendered; (b) a verbatim
  client - it sent the engine's own tokens back, so the re-render is token-identical: len(out) ==
  len(prompt), prepare keeps the prompt as it is and the hit is not counted (qfn_engine.py:1029-1032,
  server.py:6936; pinned by test_a_verbatim_client_is_not_counted_as_a_hit).
- Change: any spelling that is not token-identical - the ordinary agent case. The model's input for that
  turn now carries its own original reply instead of the re-render: the reasoning is restored (the Qwen4
  template drops reasoning the client does not send - mac-note-0321 line 8; the re-rendered prompt lacked
  the engine's reasoning tokens, the spliced one has them), the tool calls' exact argument order and bytes
  are back. Decoding then runs on different input tokens: greedy can follow a different path, sampling can
  differ - so later answers in that chat CAN differ in content from what the re-rendered prompt would have
  produced. (The class of effect is measured on the Mac in the other bundle: at t3 the parklast answer
  differed once the resume point moved - mac-note-0321 line 13; a different mechanism, same lesson: prompt
  tokens decide answers.)
- This is the feature's stated design, not a new risk the fix invents: the guard is the message LIST, not
  the reply's content - "the assistant message carried back IS the reply the engine wrote, re-spelled - a
  client that EDITS or reverts its last answer has the engine's original tokens put back in place of the
  edit" (qfn_engine.py:1015-1021, REVIEW-RESULT M3). The fix extends that semantics to EOS-ended replies;
  pre-fix it applied only to replies the decode loop remembered (max_new endings) - nearly never in
  production.
- What the manager judges: with the fix, an ordinary multi-turn agent chat gets (i) the prefix win - the
  slot's cache serves the whole prompt but the reply's last token (the 48 s -> 0.27 s class of figure at
  262K the feature cites, qfn_engine.py:926-929, upstream Strata #9262; the exact TTFT win depends on the
  engine's checkpoint/resume state - the Mac's turn3-reuse bundle is about that state), and (ii) the reply
  span of every following turn's prompt becoming the engine's own tokens, with (ii)'s answer differences
  above. There is no knob for (i) without (ii): the splice either fires (the engine's tokens) or the whole
  prompt is rendered as the client spelled it (the re-read). If the manager wants the record only where the
  client is known verbatim-ish, that is a different design (content checking - reply_words exists but was
  kept "a tool, not a guard here", qfn_engine.py:1020-1021).

## 6. QFN reference: what QFN's own server did (quoted)

Two references, both read-only: the QFN engine repo's own server (in this tree's git history - deleted as
dead code by 3b064de7d9, "engines/qfn/serve ... never ran: the shared server drives QFN through
serve/qfn_engine.py") and the upstream Strata PRs the port cites (fetched with gh api into scratch/, per
the house precedent of plan-adaptive-residency reading basalt #2544 that way).

**QFN's own server (engines/qfn/serve/server.py @ 3b064de7d9^, from git history)** - the opt-in
SAGUARO_REPLY_REUSE=1 (server.py:412-415: "the next turn's prompt keeps the reply's own token ids (what the
engine holds) up to where its text differs ... so neither re-reads the reply"): the record was made at the
SERVICE level, after the token loop - for ANY end but a disconnect, the stop-token break included:

    if stops is not None and stops.hit is not None:
        finish = "stop"
        break
    prompt = prompt + seg + extra
# The engine now holds this prompt plus the reply's own ids; the next turn's prompt reuses them
# up to where its text differs (PromptEncoder.remember_reply), not up to the first piece of the
# reply BPE would have split another way
if REPLY_REUSE and self.prompts is not None and raw_ids and not emb and not recovery_count:
    with contextlib.suppress(Exception):
        self.prompts.remember_reply(ids, raw_ids)

(server.py:6844-6852 @ 3b064de7d9^; only the `except GeneratorExit: ... raise` - the client disconnected
mid-stream - skips it.) The record itself (still in the tree, engines/qfn/tools/strata_tokenizer.py:478-500,
PromptEncoder.remember_reply): "The engine's session after a request is the prompt plus the reply's OWN ids
- which are not always what the reply's text encodes to ... Kept as an entry whose cuts are every token
boundary of the reply, the next prompt takes the reply's own ids up to where its text really differs." So
QFN's own server DID remember EOS-ended replies - the record rode the service's token loop, not the
engine's BDONE - and the equivalent of this bug did not exist there. The port (fdb5ff5945, "the code here
is our own") moved the record into the engine driver's BDONE branch - and wrote it at only ONE of the two
ends that read a BDONE; this fix closes the other, restoring the reference's coverage.

**Upstream Strata (github.com/Niko1221/Strata, PRs 9262 + the stacked 9363, both OPEN/unmerged; diffs in
scratch/pr9262.diff, scratch/pr9363.diff)** - the newer design records what each slot holds, at EVERY place
the slot's stream settles, through `_slot_hold` ("Slot b's sessions hold `stream` (a prompt and the tokens
made after it) but its last token, which the engine has not fed" - PR 9262, terminal/serve/server.py):

- the decode loop's BDONE: `self._slot_hold(self.slot_held, self.slot_last, slot, list(prompt) + out[gen0:]
  if len(out) > gen0 else [])` (PR 9262 hunk @@ -2657,7 +2754,7 @@);
- the finally's bdone_in path - the one this fix mirrors: `stream = list(prompt) + out[gen0:] if gen0 is
  not None and len(out) > gen0 else None` / `self._slot_hold(held, last, slot, stream or [])  # as the BDONE
  wait leaves it` (PR 9262 hunk @@ -2758,7 +2867,7 @@ - the same `out[gen0:]` expression our finally's
  slot_held update and our record use);
- the background `_release_slot_when_done` wait (`self._slot_hold(held, last, slot, tail if stream else [])`)
  and the solo leg's DONE (including the tokens made after the STOP, drained);
and the reuse check reads those streams at request time (`Service._q4s_splice`: "the prompt is checked
against each [slot's stream], and the one it continues furthest is used - pick_slot then sends it to that
slot"; its test harness runs a reply ending "<|im_end|>" - test_q4s_overrun.py's
test_a_closed_stream_is_stopped_and_the_next_request_runs). Same conclusion: in the QFN designs an
EOS-ended reply is recorded; our port's single-site record was the deviation.

## 7. Tests run and their results (the plan's module, one at a time)

Module: serve/test_qfn_turn_reuse.py - the feature's test module (the plan's "unit test"). CPU only: the
batch protocol is spoken by a fake engine (a python subprocess) behind the real StrataEngine; no GPU, no
real engine, no card. Command: `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_qfn_turn_reuse -v`.

1. With the test added, BEFORE the fix (red - the bug reproduced): Ran 30 tests, FAILED (failures=1):
   test_a_reply_that_ends_at_the_stop_token_is_remembered_too failed with "AssertionError: False is not
   true : the reply ended at the stop token and was never remembered (PLAN-turnreuse-eos)" - the ring was
   empty exactly as mac-note-0321 describes. The other 29 passed (the nonfinite-guard test green
   trivially - remember never ran at all pre-fix). Committed as c5bf7c920d (the test file only).
2. AFTER the fix (green): Ran 30 tests, OK - 0 failures. The new test prints the splice line
   ("[saguaro] the reply the client sent back is the engine's own: 320 tokens of its spelling set aside for
   the 5 the engine wrote"), so the end-to-end splice fires on an EOS-ended reply; the module's 28
   pre-existing tests pass unchanged (the decode-loop path's behaviour is byte-identical - the helper is
   the old block verbatim).
3. The EngineRemembers class re-run after the fix: Ran 5 tests, OK (the two splice lines above: 332-token
   prompt for the pre-existing test, 320-token for the EOS test - both gen 5).
4. `ast.parse` over serve/qfn_engine.py: ok. No other module run (the plan names this one).

Commits (named paths, no attribution lines):
- c5bf7c920d - the red test (serve/test_qfn_turn_reuse.py).
- 4feaaeb43c - the fix (serve/qfn_engine.py).
- this report (REPORT-turnreuse-eos.md, force-added past the shared info/exclude that names it).
Step 1 (the confirmation) changed no tracked file: its notes are scratch/CONFIRM-turnreuse-eos.md
(git-ignored; the report carries their content) and the QFN diffs scratch/pr9262.diff + scratch/pr9363.diff.

## 8. Files changed

- serve/qfn_engine.py (+34/-15): `_remember_turn` (qfn_engine.py:2386-2407); the decode loop's BDONE branch
  calls it (qfn_engine.py:2707-2712); the finally's bdone_in path calls it behind the finish check
  (qfn_engine.py:2733-2746).
- serve/test_qfn_turn_reuse.py (+171/-2): the module docstring's paragraph; FAKE_EOS + fake_eos; EosTok;
  `_engine(script_src=...)`; the two tests (§4).
- REPORT-turnreuse-eos.md: this report.
- scratch/ (git-ignored, left as evidence): CONFIRM-turnreuse-eos.md, pr9262.diff, pr9363.diff.

## 9. Open questions for the manager

1. The production log count (§2) - not run here (the run's constraint forbids /opt/llm); the one-liner is
   there. Pre-fix expectation: 0.
2. The §5 judgement: the splice now fires in ordinary multi-turn agent chats - the engine's own tokens go
   back into the prompt (reasoning restored, exact bytes), later answers can differ, and there is no knob
   for the prefix win without it. The semantics are the feature's designed ones (fdb5ff5945, REVIEW-RESULT
   M3); the fix only makes the record exist for the ordinary reply end. Ship as-is, or want a
   content-checked guard (reply_words) first?
3. Non-EOS stop-token ends are still not remembered: the finally's BDONE read is gated on
   `out[-1] in EOS_IDS` (qfn_engine.py:2733, pre-existing #1869), so a reply the consumer ended at a
   stop token outside the engine's EOS (other vocabularies' <|user|>-family markers) is not recorded - the
   engine does not stop on those (it keeps decoding until the BSTOP lands), so "completed reply" is
   arguable there. Out of this plan's scope; flagged for a decision.
4. A BDONE that does not arrive within the finally's 2 s (`_bdone_after_eos` -> None, the background wait
   takes over, qfn_engine.py:2143-2160/2756-2780) leaves the reply unremembered - the record waits for no
   uncertain BDONE. The real engine prints BDONE in the same window as EOS (#1869); if field runs show
   slow BDONEs, remembering from the background wait's collected stream is a follow-up. Not done.
5. The Mac's q1-turn3-reuse bundle (checkpoint/floor retention across a disk round trip,
   ref/mac-note-0321.md lines 4-14) is an independent mechanism that also changes later turns' prompts /
   answers (its t3 measurements). If both land, their effects compose on the same chats - the parklast
   shape's answer differences are the turn3 bundle's, not this fix's. Sequencing is the manager's.
6. CHANGELOG/VERSION: untouched (the plan names none; the release step adds the note - the 1.3.6
   precedent for this feature is 9d229df8ab).

## 10. GPU / card checks left to the manager

None owed from this change: it is Python-only in the shared server's engine driver - no engine code, no
compile, nothing that needs a card. The module's tests are CPU-only by construction (the fake engine
behind the real StrataEngine). Optional live witnesses, if the manager wants them on a card box:
- the production-log count of §2, and on a fresh server: a real two-turn agent chat (a client that sends
  the reply back re-spelled) - the second turn's request should log "[saguaro] the reply the client sent
  back is the engine's own: ... the N the engine wrote", with the TTFT dropping to the cached-prefix
  figure; /metrics' turn_reuse figures (kept/hits/missed) should show the hit.
- The Mac note's card checks (compile generate.cpp on CUDA/HIP; repeat the parklast 3-turn shape) belong
  to the turn3-reuse bundle (open question 5), not to this fix - this fix touches no C++.

## 11. Run compliance

No GPU: nothing compiled, no engine run, no nvidia-smi; the only processes were the unit tests' fake
python-subprocess engines and the venv's python. No sub-agents. No questions asked or asked-for. Relative
paths only (the one absolute path, /opt/llm/saguaro/.venv/bin/python, is the run's sanctioned interpreter);
no cd, no git stash, no pkill/pgrep -f, no git add -A (named-path commits); nothing outside the worktree
read, listed or written (the /opt/llm production log was NOT touched - §2; the upstream PR diffs were
fetched with gh api into scratch/, network reads, no out-of-worktree paths; the deleted engines/qfn/serve
was read from git history only). The plan's named test module run one at a time (three runs: red, green,
class re-verification). Commits after each step, no attribution lines.