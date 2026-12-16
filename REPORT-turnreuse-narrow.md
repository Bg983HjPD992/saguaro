# REPORT-turnreuse-narrow.md - the reply splice behind a switch, narrowed to what the model was trained on, and measurable

PLAN-turnreuse-narrow.md, base turnreuse-eos (3773489108, its REVIEW-RESULT; ref/REPORT-turnreuse-eos.md,
ref/mac-note-0321.md). Ken 12-15: the splice must not hand the model reasoning its chat template would have
dropped - restoring earlier reasoning is input the model was not trained on, and it piles up (each spliced turn
becomes the next prompt's prefix). Four commits carry the plan's steps 1-4: the whole reply splice behind
`SAGUARO_TURN_SPLICE` (default 0 - off is today's behaviour exactly: no turn is remembered, no prompt is spliced,
a request carries no `_turn` key at all); with it on, the narrowed rule (a remembered reply goes back in only
where the template would keep its reasoning in the new prompt - no user message follows it, a tool-call loop
continuing - or where the reply had none; the rule is read off the renderers, not hard-coded as "last
assistant"); the splice's counters on GET /metrics (`turn_reuse`) and one log line every 5 minutes while they
move, including the reply's reasoning tokens (0 whenever a user message follows - the rule's own figure); and
the plan's four tests on the module's fake engine (34 OK). Step 5 is §5 below: the real-use test plan for the
manager (replay real opencode + Hermes sessions on a beta, switch off and on; and a day of one host's agents).
No GPU: nothing in this change compiles or runs on a card; every test is CPU-only by construction.

---

## 0. What changed (the plan's steps, in commits)

| step | commit | what |
|---|---|---|
| 1 | 2f80d39869 | `SAGUARO_TURN_SPLICE` (default 0), prepare()'s gate, one startup line, the SETTINGS.md row; the module runs with the switch on (SpliceEnv); test_turn3_reasoning_prefix.py skipped with the reason |
| 2 | 0726c6633f | the narrowed rule: `ChatTemplate.keeps_reasoning_at` (frontend.py:133), `reply_reasoning_len`/`reply_reasoned` (qfn_engine.py:922-948), `TurnReuse.splice`'s pass-over (qfn_engine.py:1057-1063), prepare() passing both facts (server.py:6996-6999) |
| 3 | 4f9e2e04e4 | the counters: `saved`/`reasoning` + the verbatim-client pass-over (qfn_engine.py:976-982, 1077-1085), GET /metrics `turn_reuse` (server.py:6691-6699), `start_turn_splice_watch` (server.py:5460-5491), started from start_telemetry behind the switch (server.py:5416), the SETTINGS.md row extended |
| 4 | 6a7cd91c2c | the plan's four tests + `Q4EosTok` (test_qfn_turn_reuse.py:462, 652-784): module 34 OK |
| 5 | this report §5 | the real-use test plan for the manager |

## 1. The switch (step 1)

`SAGUARO_TURN_SPLICE`, read per request (`turn_splice_on()`, server.py:311-316 - the `SAGUARO_CACHE_CLEAR_API`
shape; a running server picks the change up on its next request). **Off (the default)** is today's behaviour
exactly, and not merely "nothing is spliced": prepare() does not put `_turn` on the request at all
(server.py:6984), so a non-qfn engine's request is unchanged (REVIEW-RESULT N1's feature-OFF path), the engine
remembers nothing, the ring stays empty, and every prompt is the plain render. **On (1)**, the narrowed splice
below runs. One startup line when on (server.py:12969-12972): "[saguaro] turn splice: on
(SAGUARO_TURN_SPLICE=1) - a client's carried-back reply goes back into the next prompt as the engine's own
tokens, where the chat template keeps the reply's reasoning (or it had none)".

Registration: the switch is the server's own (Python). Neither list takes it - tools/gen_env_switch_table.py
scans src/ and engines/ C-family reads alone, tools/test_repeatable_switches.py reads engines/qfn/src alone -
the port-cache-clear-api precedent: no regeneration owed. Both ran green anyway (--check rc 0; 5 OK), and the
docs/SETTINGS.md row (docs/SETTINGS.md:2437) is what tools/test_settings_doc.py enforces (5 OK over the row,
step 3 re-run after the row grew the figures).

The module's classes that drive prepare() run with the switch on (SpliceEnv, test_qfn_turn_reuse.py:51 - the
test_cache_clear.py save/set/restore shape); a test that wants the switch off sets it in the test.

## 2. The narrowed rule (step 2)

Ken's rule, implemented as the plan says - read off the renderers, not hard-coded as "last assistant":

**What the template would do** - `ChatTemplate.keeps_reasoning_at(messages, index)` (serve/frontend.py:133),
the renderers' own positional rules:
- **Qwen4** (serve/qwen4_encoding.py's normalize_messages, its `preserve_thinking=false`): reasoning survives
  only on and after the last user turn (`index >= last_user`) - a tool or system message never begins a new user
  task, and with no user turn at all every reasoning is kept. This is the Qwen4-35B-A3B pack's own rule.
- **Qwen3.x jinja** (serve/chat_template.jinja's `last_query_index`): an assistant keeps its reasoning only
  after the last query (`index > last_query`), where the last query is a user message whose content is not a
  `<tool_response>` wrapper - the template's own exemption. With no query at all, none is kept (the template's
  default).
- **A template that keeps no past thinking** (`keeps_thinking` false - frontend.py:100) keeps none anywhere; a
  template family with no encoded rule (GLM, DeepSeek, MiniMax, Hy4, ERNIE, Inkling - `keeps_reasoning_at`
  falls through to False) is treated as dropping: conservative, the plain render follows. Ken's rule is stated
  for Qwen4/Qwen3; encoding the other families is new work if the manager wants it (§8.4).

**What the reply carried** - `reply_reasoning_len(ids, gen, hist, think_ends)` (serve/qfn_engine.py:922-943),
read off the record's own tokens against the server's end-of-thinking ids (`think_end_id`,
`think_end_id_alt`; prepare passes both, server.py:6997-6999):
- a think-end token in the reply: the reasoning is what came before it - none when the reply opens with the
  close (the model closed the block without thinking);
- no think-end in the reply: the generation prompt's last token tells thinking-off (it ends on the close - the
  Qwen4 pack's compact `<think></think>` form) from a reply cut mid-reasoning (the prompt ends on the open
  block), and anything else counts as reasoning - the safe side, the splice falls back rather than put reasoning
  back where the template drops it.

**The pass-over** (serve/qfn_engine.py:1057-1063): a record whose reply carried reasoning is passed over when
`keep` is false, counted "a new user turn follows"; the plain render follows - the engine re-reads from there,
as trained. `keep` None (the rule's own tests call splice directly) asks no question: the splice runs as
before. The rule is an ADDITIONAL pass-over: every condition of REPORT-turnreuse-eos §5 still holds ahead of it
(the history ends just before the carried reply, the message there is an assistant's, the prompt splits where
the messages do, the history's tokens are the remembered ones) - it can only refuse, never loosen.

**The clients' spellings are covered** because the rule never looks at the reply's content: the guard is the
message LIST and the position (REVIEW-RESULT M3, unchanged). opencode's dropped `reasoning_content` and
re-ordered tool-call arguments, Hermes' `<hermes:answer>` wrapper with folded whitespace - all of it is the
client's spelling of the same assistant message; what decides the splice is the message at `at` (an assistant's,
with a new turn after it or not) and the record's own tokens. The module's recorded-shape tests (opencode's and
Hermes' turns) pass unchanged under the rule where the reply had no reasoning (ByteTokenizer names no
end-of-thinking token - see §8.2), and the tool-loop test passes with reasoning (the loop keeps it).

**What the rule changes about the eos report's §5 answer analysis**: the "answers can differ" class narrows to
the turns where the splice still fires - tool-call loops (reasoning restored where the template keeps it) and
user turns after replies that had no reasoning (thinking-off, or closed without thinking - the engine's own
tokens where the client re-spelled). A user turn after a reasoned reply now gets the plain render: the model
sees exactly what its template would have shown it, and the later turns' prompts track the plain render's -
which is also what defuses the turn3-reuse bundle's mechanism (§8.1).

## 3. The counters and the periodic line (step 3)

GET /metrics carries `turn_reuse` (server.py:6691-6699; null on an engine without a turn log):

```json
"turn_reuse": {"kept": 5, "hits": 1, "saved": 315, "reasoning": 2,
               "missed": {"a new user turn follows": 4}}
```

- `kept` - turns remembered (the ring's length, KEEP=8);
- `hits` - turns whose reply went back in as the engine's own tokens (a verbatim client - it sent the
  engine's own tokens back, the splice hands back the prompt unchanged - is NOT a hit, REVIEW-RESULT L3; it is
  counted as a pass-over, "a verbatim client", so the plan's four pass-over reasons - new user turn, history
  moved, no split, verbatim client - are all in `missed`, beside the pre-existing "not the last turn", "the
  history moved", "no reply carried back", "nothing remembered");
- `saved` - the prompt tokens the hits put back as the engine's own, `len(ids) + len(gen)` per hit
  (qfn_engine.py:1081): the prefix the slot's cache can serve. What the engine ACTUALLY skipped is its own
  read figures' to say - the per-turn record's `reused_tokens`/`read_tokens` (docs/USING.md, Per-turn records)
  and the engine log's PP/RESUME lines - `saved` is the splice's own figure, an upper bound by construction;
- `reasoning` - of the saved, the spliced replies' reasoning tokens (`reply_reasoning_len` per hit,
  qfn_engine.py:1082). **0 whenever a user message follows**: the rule refuses exactly those splices, so the
  figure grows only on tool-call loops (and user turns after replies that had no reasoning, which contribute
  0) - the narrowed rule's own figure, and the plan's "must be 0" is structural, not observed;
- `missed` - every pass-over by reason, sorted.

One log line every `TURN_SPLICE_LOG_S` (300 s) and only when the figures moved since the last line - an idle
server says nothing (`start_turn_splice_watch`, server.py:5460-5491; a daemon thread from start_telemetry
behind the switch, server.py:5416; figures under the ring's own lock):

```
[saguaro] turn splice: 1 hit(s), 250 prompt tokens put back as the engine's own (2 of them reasoning;
0 whenever a user message follows), 1 turn(s) remembered, passed over: a new user turn follows x3.
GET /metrics (turn_reuse).
```

Each hit also prints its own line, as before (server.py:7001-7003: "[saguaro] the reply the client sent back
is the engine's own: N tokens of its spelling set aside for the M the engine wrote") - so a run's log counts
the hits one way or the other, and the two counts must agree (§5.3).

## 4. The tests (step 4)

The plan's four, on the module's fake engine (the batch protocol spoken by the fake behind the real
StrataEngine, as the module has always done), all in serve/test_qfn_turn_reuse.py:

- `Q4EosTok` (test_qfn_turn_reuse.py:462): EosTok with the pack's two think tokens at the Qwen4-35B-A3B
  ids (`<think>` 248068, `</think>` 248069), so the server's `think_end_id` names the close and the rule is
  LIVE on the tokenizer. The close is not a stop token (the server's stop_ids are the turn-end literals), so
  the answer runs past it to the EOS as it does on the pack.
- The helper's turn (`_turn1_reasoned`, :654): the fake slot writes 'A' 'B', the close, 'C' 'D', the engine's
  EOS - the consumer splits reasoning "AB" / content "CD" at the close, the record's reply is reasoned
  (`reply_reasoning_len` 2), and the client sends it back without its reasoning (opencode's shape).
- **A tool-call loop splices** (:677): a tool result after the reply - keep True, the splice fires, the
  engine's own tokens go back in reasoning included (the record's span token for token at the prompt's head),
  hits 1, `reasoning` 2, `saved` len(ids)+len(gen).
- **A new user turn does not** (:699): hits 0, missed "a new user turn follows" 1, the prompt the plain render
  exactly.
- **Reasoning never reappears after a user message** (:719): the promise itself - the prompt is the template's
  own render of the client's spelling (where the carried reply has no reasoning), the engine's reply block is
  not in it, hits 0.
- **Accumulation over five turns** (:740): five turns each carrying the last reply back with a new user turn
  after it - every prompt the plain render's, exactly, nothing accumulating, all five turns kept in the ring,
  four pass-overs counted; then a tool-call loop - the first hit, the engine's own tokens in, the prompt NOT
  the plain render's, `reasoning` 2, `saved` len(ids)+len(gen).

One finding the assertions were built around (scratch/verify_step4.py): under an undefined `preserve_thinking`
- which is what a production request carries (the knob is a client's, frontend.py:199) - the Qwen3.x jinja
renders a think block for EVERY assistant turn, an empty one (`<think>\n\n</think>\n\n`) when the message
carries no reasoning. So the close token alone is not a witness of reasoning in a plain render; the tests'
witnesses are the exact plain-render equality and the engine block's absence, and the rule's question is the
template's training-matched rule (preserve_thinking=false's shape), which is the conservative reading Ken's
rule asks for.

Module: **34 OK** (the plan's 30 + these 4; 6.7 s). The plan names this module and no others for step 4; it
was run alone.

## 5. The real-use test plan for the manager (step 5)

What the plan asks: replay real opencode + Hermes sessions on a beta with the switch off and on - TTFT per
turn, tokens re-read, prompt length growth, reply length and thinking tokens per turn, and the answers'
agreement - plus how to run one host's agents on it for a day. No GPU was used to write it; everything below
runs on the beta host. The change is pure Python in the shared server - no engine code, no compile, nothing
that needs a card beyond running beta normally.

### 5.1 What is measured, and from where

Every figure the plan names already has a machine-readable surface - docs/USING.md, "Per-turn records" (the
engine log's prose lines are not an interface; the per-turn record is):

| the plan's figure | surface |
|---|---|
| TTFT per turn | the per-turn record's `first_token_ms` (arrival to the first answer token) |
| tokens re-read | `read_tokens` (what the engine actually read) beside `reused_tokens` (the part it already held - the splice's win shows up HERE, on spliced turns: the prefix the cache serves) |
| prompt length growth | `prompt_tokens` per turn, per `conversation` - the accumulation check (§5.4) |
| reply length per turn | `generated_tokens` (the turn's tokens, end-of-turn included - the usage's `completion_tokens`) |
| thinking tokens per turn | the response's `reasoning_content` (the thinking text the client receives - its token length is the turn's thinking tokens; the replay script counts them with the server's tokenizer, or records characters as a proxy) - and for SPLICED replies only, /metrics `turn_reuse.reasoning` |
| the answers | the responses themselves - `content` per turn, per arm |
| the splice's own activity | /metrics `turn_reuse` (kept/hits/saved/reasoning/missed), the log's per-hit line ("the reply the client sent back is the engine's own: ..."), the periodic "turn splice:" line, the startup line |

Turn on `"turn_log": true` in the run config (docs/SETTINGS.md:2619): every record appends as one JSON line to
`<engine log name>-turns.jsonl` - the file is the replay's dataset; `GET /metrics/turns?since=...` is the live
poll. The key works on `/metrics` too.

### 5.2 Building the replay from real sessions

Sources: real opencode and Hermes sessions - the host's session files (wherever the install keeps them; the
manager knows), and the engine log beside them. What the replay needs is the ordered message list the client
SENT, with every assistant reply in the client's own spelling - the shapes the module's tests record
(test_qfn_turn_reuse.py's header, lines 14-17):

- **opencode**: the assistant message with NO `reasoning_content` (dropped), its tool-call arguments in
  another order than the engine wrote them;
- **Hermes**: the answer wrapped in its own tags (`<hermes:answer>...</hermes:answer>`), whitespace folded.

Where a session file keeps only final texts, reconstruct the client's spelling from those shapes (the module's
tests are the spec - Hermes' wrapper test and opencode's re-ordering test are the two recorded turns). The
replay harness then POSTs turn by turn to beta's `/v1/chat/completions`: turn k sends the list built the way
the client builds it - the server's reply appended as the CLIENT spells it (reasoning stripped, wrapper/
re-ordering applied), never as the server answered it. Leave `temperature` unset: the server's default is
greedy, so each arm is deterministic given its own prompts. tools/qwen4/ckpt_reuse_bench.py is the existing
replay-bench shape to borrow from (conversations, client-side TTFT clocks, the report read from the engine log
and the client) - but note its history handling is INVERTED on purpose: it appends replies EXACTLY as answered
(that is SAGUARO_CKPT_LIVE_REUSE's firing condition); this replay must re-render and strip, or the splice's
question never arises.

### 5.3 The A/B

Two runs of the SAME replay against the SAME beta, one server restart between (the switch is read per
request, but a fresh server keeps the log, the ring and the records clean):

- **arm A**: `SAGUARO_TURN_SPLICE` off (unset - the default). Every prompt is the plain render; nothing is
  remembered; the startup line is absent.
- **arm B**: `SAGUARO_TURN_SPLICE=1`. The startup line present.

Same sessions, same order, same gaps; deterministic replay makes the request bytes identical per arm up to
what the server answers. Collect per arm: the turns JSONL, the server log, `/metrics` snapshots
(`turn_reuse`), and the responses.

Two consistency checks on arm B's own data, before comparing arms:
1. the log's per-hit line count == /metrics `turn_reuse.hits` (every hit prints exactly one line,
   server.py:7001-7003; the two counts span the server's life together - an engine restart carries the
   figures' object across and empties only the ring, qfn_engine.py:1395-1402);
2. the last periodic "turn splice:" line's figures == /metrics `turn_reuse` (the line is change-gated, so the
   last one always matches the counters).

### 5.4 What to compare, per the plan's figures

- **TTFT per turn** (`first_token_ms`, A vs B): turns whose prefix holds in B (the splice fired) should drop to
  the cached-prefix class of figure - the 48 s -> 0.27 s at 262K the feature cites; the exact win depends on
  the engine's checkpoint/resume state (the turn3-reuse bundle's subject). Turns that were passed over
  (`missed`'s reasons) get no win - that is the narrowing rule's measured cost: how many turns, and why
  (the `missed` breakdown).
- **Tokens re-read** (`read_tokens`, `reused_tokens`): B's spliced turns should show `reused_tokens` at the
  whole prompt less the reply's last token and `read_tokens` near zero; passed-over turns read like A. The
  `saved` figure is the splice's own upper bound - the record's `reused_tokens` is what the engine says it
  skipped (§3).
- **Prompt length growth** (`prompt_tokens` per conversation, A vs B): THE narrowing rule's promise. B's
  prompts should track A's - the plain render's - across every user turn: no reasoning pile-up, no growth
  beyond A's, turn after turn. B's prompts differ from A's ONLY where a splice fired (a tool-call loop, or a
  user turn after a reply that had no reasoning), and there they differ by exactly the engine's reply span.
  Plot `prompt_tokens` per turn per conversation for both arms; the flat-tracking line is the evidence Ken's
  rule asked for.
- **Reply length and thinking tokens per turn** (`generated_tokens`, the response's `reasoning_content`):
  B's loop turns see the reasoning in their prefix, so their replies can differ in length and thinking; across
  a long session B's thinking tokens per turn should NOT grow (the plan's "maybe longer thinking" concern -
  measure, do not assume: A is the control, both arms greedy).
- **The answers' agreement** (content per turn, A vs B): exact-match rate per turn, and the list of divergent
  turns. Expected pattern: agreement until the first spliced turn in B, divergence from there through that
  conversation (a different reply changes the history the next turn carries back, so the plain renders differ
  in content too - REPORT-turnreuse-eos §5's "answers can differ" class, now narrowed to the turns where the
  splice still fires). The manager judges how much divergence the product accepts; the rule has already
  removed the class the narrowing is for (reasoning restored where the template drops it).

### 5.5 One host's agents, for a day

Point a real opencode (or Hermes) install at beta - the client's provider base URL to beta's server - and run
normal work on it for a day: real tasks, real tool loops, the agent's own pacing. `turn_log` on. Then:

- the periodic "turn splice:" lines are the day's story in one line each (hits, tokens saved, reasoning,
  remembered turns, every pass-over by reason);
- /metrics `turn_reuse` for the exact figures; the log's per-hit lines count the hits (check 1 of §5.3);
- per conversation: `prompt_tokens` growth (the §5.4 promise, in production), `first_token_ms` (are the
  spliced turns the fast ones?), `generated_tokens` and the `reasoning_content` lengths (thinking tokens flat
  across a long session?);
- `finish`/`error` distribution: a pass-over is the plain render, so the splice adds no failure mode - an
  `error` cluster with B is worth a look, an expected-zero;
- anomalies to investigate: `reasoning` growing while the day's conversations show no tool-call-loop shapes
  (the rule makes that structurally impossible - if observed, the rule is not doing its job); pass-overs
  dominated by "the history moved" or "the prompt does not split" (the client's spelling breaks the prefix -
  the feature is not winning, and the spelling is worth a look); hits 0 all day (the client never carries a
  reply back in a splicable shape).

### 5.6 What the manager decides with it

1. the narrowing rule's promise holds in production: B's prompt lengths track A's across user turns (§5.4);
2. the prefix win is kept where it is safe (loops; replies without reasoning) and its cost is counted
   (`missed`'s "a new user turn follows");
3. the answers' agreement rate, and whether the divergence after a spliced turn is acceptable (§5.4);
4. whether `SAGUARO_TURN_SPLICE` defaults to 1 (today: 0 - off is today's behaviour exactly).

## 6. Files changed

- serve/server.py - `turn_splice_on()` (:311-316), `TURN_SPLICE_LOG_S` (:321), prepare()'s gate and the two
  facts (:6983-7004), metrics' `turn_reuse` (:6691-6699), `start_turn_splice_watch` (:5460-5491) + its start
  from start_telemetry (:5416), the startup line (:12969-12972).
- serve/qfn_engine.py - `reply_reasoning_len`/`reply_reasoned` (:922-948), `TurnReuse`'s counters
  (:976-982), the pass-over and the hit figures (:1057-1085), `figures()` (:1091-1095).
- serve/frontend.py - `ChatTemplate.keeps_reasoning_at` (:133-167).
- serve/test_qfn_turn_reuse.py - SpliceEnv (:51), Q4EosTok (:462), the reasoned-turn helper and the plan's
  four tests (:652-784); the slot-answered test's scenario moved to a tool-call loop in step 2.
- serve/test_turn3_reasoning_prefix.py - skipped, the reason in its docstring (§8.1).
- docs/SETTINGS.md - the `SAGUARO_TURN_SPLICE` row (:2437), extended in step 3 with the figures and the line.

## 7. Tests run and their results (the plan's module, one at a time)

- step 1: `serve.test_qfn_turn_reuse` 30 OK; `tools/gen_env_switch_table.py --check` rc 0;
  `tools.test_repeatable_switches` 5 OK; `tools/test_settings_doc.py` 5 OK (the new row).
- step 2: `serve.test_qfn_turn_reuse` 30 OK; scratch/verify_narrow.py (left as evidence, untracked):
  reply_reasoning_len's five shapes, the rule's four outcomes through splice(), keeps_reasoning_at over both
  template families + the tool_response exemption + the no-query and no-user-turn defaults +
  keeps_thinking false.
- step 3: `serve.test_qfn_turn_reuse` 30 OK; `tools/test_settings_doc.py` 5 OK (the extended row);
  scratch/verify_narrow.py extended (the counters' four outcomes, the verbatim pass-over) and
  scratch/verify_watch.py: /metrics' turn_reuse figures after a tool-loop hit (kept 1, hits 1, saved 250,
  reasoning 2) and the periodic line printing when the figures move.
- step 4: `serve.test_qfn_turn_reuse` **34 OK** (6.7 s), run alone as the plan names; scratch/verify_step4.py
  ran the tests' assumptions first (the tokenizer's ids through the service's eyes, the consumer's split at
  the close, the loop's hit, the pass-over) - it is where the empty-think-block finding (§4) came from.
- serve/test_turn3_reasoning_prefix.py: SKIPPED, not run - the plan names the module one at a time, and the
  file is skipped by decorator with the reason in its docstring (§8.1).

## 8. Open questions for the manager

1. **serve/test_turn3_reasoning_prefix.py** (skipped in step 1, its docstring carries the analysis): PLAN-
   turnreuse-narrow supersedes the premise it pins - its t2 carries t1's reasoned reply back with a user
   message after it, which the narrowed rule refuses (and with the switch off - the default - nothing splices
   either), so the checkpoint story it tells moves with it: without the t2 splice, t2's and t3's prompts are
   plain renders, the saved conversation diverges from t3's prompt at the END of t2's checkpoint rather than
   below it, and both turn checkpoints stay prefixes of t3's prompt - the read resumes at t2's, not from 0.
   Note what follows for the turn3-reuse bundle: on a switch-on server the narrowed rule DE-FUSES the
   t3-full-reread mechanism for user turns (the splice that moved the resume point below t3's prompt no
   longer happens); the bundle's engine-side fix (slot_grid_settle keeping the previous turn's restore point)
   still matters for the shapes where splices remain (tool-call loops) and for switch-off servers. The
   bundle's owner updates the test for the narrowed rule - this report's §8.1 and the test's own docstring
   carry the analysis.
2. **Tokenizers that name no end-of-thinking token**: `think_ends` empty expresses no reasoning shape, so no
   reply is treated as reasoned there - the narrowed rule changes NOTHING on such a pack (splices run as
   before the narrowing: kept, counted, but never refused for reasoning). The Qwen4-35B-A3B pack names it
   (248069); any pack whose vocabulary lacks the close token keeps the pre-narrowing splice behaviour. If a
   deployed pack is in that case, the manager should know its runs do not exercise the rule.
3. **The thinking-off tail check is exact for the Qwen4 form, conservative for the Qwen3.x jinja form**: the
   Qwen4 pack's thinking-off generation prompt ends on the close (the compact `<think></think>` -
   `_compact_think`'s own detection), so a thinking-off reply is classified as having no reasoning and is
   spliced; the Qwen3.x jinja's thinking-off generation prompt ends on the whitespace AFTER the close, so
   there a thinking-off reply is conservatively classified as reasoned - a user turn after it is passed over
   (a lost prefix win on that form, not a safety hole: the plain render follows). The deployment target
   (Qwen4-35B-A3B) is the exact case.
4. **Template families outside Qwen4/Qwen3.x** (GLM, DeepSeek, MiniMax, Hy4, ERNIE, Inkling): no rule is
   encoded for them, `keeps_reasoning_at` returns False - reasoned replies are never spliced (conservative:
   the plain render, what the model was trained to see), replies without reasoning still are. Ken's rule is
   stated for Qwen4/Qwen3; encoding the other families' positional rules is new work if the manager wants
   their prefix wins too.
5. **`saved` is the splice's figure, an upper bound** (§3): the prefix the slot's cache can serve
   (len(ids)+len(gen) per hit); what the engine actually skipped is the per-turn record's `reused_tokens`/
   `read_tokens` and the engine log's own figures. The plan's "tokens saved" is `saved`; the cross-check is
   §5.4's.
6. **The verbatim client** counts as a pass-over ("a verbatim client"), not a hit (REVIEW-RESULT L3): it sent
   the engine's own tokens back, so the splice changes nothing and counting it would overstate hits. The
   plan's four pass-over reasons are all in `missed`.
7. **The default**: the switch ships at 0 (off = today's behaviour exactly). Whether it defaults to 1 is the
   manager's call on §5's evidence.

## 9. Run compliance

No GPU: nothing compiled, no engine run, no nvidia-smi; the only processes were the unit tests' fake
python-subprocess engines and the venv's python. No sub-agents. No questions asked or asked-for. Relative
paths only (the one absolute path, /opt/llm/saguaro/.venv/bin/python, is the run's sanctioned interpreter);
no cd, no git stash, no pkill/pgrep -f, no git add -A (named-path commits: 2f80d39869, 0726c6633f,
4f9e2e04e4, 6a7cd91c2c, and this report's - force-added past the shared info/exclude that names
REPORT-*.md, the house way); nothing outside the worktree read, listed or written. The plan's named test module
run one at a time (serve.test_qfn_turn_reuse at each step; the three tools/ checks at the steps that touch
their surfaces). scratch/ holds the verification scripts as evidence (verify_narrow.py, verify_watch.py,
verify_step4.py - untracked, as scratch is); no attribution lines in any commit.