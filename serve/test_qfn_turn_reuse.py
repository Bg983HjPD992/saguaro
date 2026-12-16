"""serve/test_qfn_turn_reuse.py - PLAN-port-conv-reuse: an agent's re-rendered reply must not re-read the whole prompt.

An agent client (opencode, Hermes) sends the conversation back with our last reply in it, spelled its own way: the
reasoning_content left out, a tool call's arguments in another order, the whole thing inside a wrapper of its own.
Those tokens are not the ones this server's prompt carried, so the prompt's token prefix breaks where the reply
starts and the engine reads the whole conversation again - 48 s to the first token at 262K against 0.27 s when the
prefix holds (upstream Strata #9262 and the stacked #9363).

serve/qfn_engine.py's TurnReuse remembers one answered turn by its tokens - the prompt as sent, how many of its
last tokens were the generation prompt's, every token the engine made for the reply, and the request's messages -
and serve/server.py's prepare() puts the engine's own tokens back where the client's spelling was, when the request
carries that reply back and nothing before it moved.

The turns below are recorded shapes, not hand-made tokens: opencode's (an assistant message with no
reasoning_content, its tool-call arguments re-ordered) and Hermes' (the answer wrapped in its own tags, the
whitespace folded).  CPU only: no GPU, no real engine - the batch protocol is spoken by a fake engine behind the
real StrataEngine, as in test_qfn_finish_slot.py.

PLAN-turnreuse-eos added the reply's other end: the one that ends at the engine's EOS - where the consumer stops
the answer and leaves (server.py's stop-token break), the BDONE behind it is read at the generator's finally
(#1869), and the record must be made there too (before, only the decode loop's BDONE branch remembered, so an
EOS-ended reply's splice never fired).

PLAN-turnreuse-narrow put the whole splice behind a switch: SAGUARO_TURN_SPLICE (default 0 - no splice at all,
the prompt is the plain render and no turn is remembered for one), and with it on, narrowed to what the model was
trained on: a remembered reply goes back in only where the chat template would keep its reasoning in the new
prompt (no user message follows it - a tool-call loop continuing) or where it had none.  The classes below that
drive prepare() run with the switch on (SpliceEnv); a test that wants the switch off sets it in the test.
"""
import contextlib
import io
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import serve.qfn_engine as qe  # noqa: E402
from serve.frontend import ChatTemplate, openai_to_messages  # noqa: E402
from serve.qfn_engine import TurnReuse, reply_words  # noqa: E402
from serve.server import ByteTokenizer, Service, openai_chunks, openai_collect  # noqa: E402

SWITCH = "SAGUARO_TURN_SPLICE"


class SpliceEnv(unittest.TestCase):
    """The switch in and out of the environment around every test (the test_cache_clear.py shape): prepare() reads
    it per request, so a test sets it live - and leaves the host's environment as it found it."""

    def setUp(self):
        self._was = os.environ.get(SWITCH)
        os.environ[SWITCH] = "1"

    def tearDown(self):
        if self._was is None:
            os.environ.pop(SWITCH, None)
        else:
            os.environ[SWITCH] = self._was

# A batch slot that answers, then stops: the admission's own token (T) and the window's (BT), then the BDONE that
# ends the turn.  --fin sets the slot's BDONE finish.  As in test_qfn_finish_slot.py: CPU only.
FAKE = r'''import queue, sys, threading, time
args = sys.argv[1:]
slots = int(args[args.index("--batch") + 1]) if "--batch" in args else 0
lines, quit_ = queue.Queue(), threading.Event()
def reader():
    for l in sys.stdin:
        l = l.strip()
        if l == "QUIT":
            quit_.set()
        elif l:
            lines.put(l)
    lines.put(None)
threading.Thread(target=reader, daemon=True).start()
print(f"INFO engine=0.1.50 batch_slots={slots}", flush=True)
print("READY 262144 stop", flush=True)
active = {}
def window():
    for b in sorted(active):
        left, produced = active[b]
        if not left:
            continue
        t = left.pop(0)
        produced += 1
        print(f"BT {b} {t}", flush=True)
        if not left:
            print(f"BDONE {b} {produced} stop 1.0", flush=True)
            del active[b]
        else:
            active[b] = [left, produced]
        time.sleep(0.01)
while not quit_.is_set():
    try:
        line = lines.get(timeout=0.02)
    except queue.Empty:
        line = ""
    if line and line.startswith("BGEN "):
        f = line.split()
        print("T 65", flush=True)                                # the admission's own token: 'A'
        print("DONE 1 8 5.0 10.0 length 0 0 0", flush=True)
        active[int(f[1])] = [[66, 67, 68, 69], 1]                # the slot writes 'B'..'E', never a stop
        print(f"BADM {f[1]} 1", flush=True)
        continue
    if not line:
        window()
print("bye", flush=True)
'''

# The same fake slot, but the answer ends on the engine's own EOS (248046, <|im_end|>: in serve/qfn_engine.py's
# EOS_IDS and the server's stop_ids alike): the consumer stops the answer there and leaves, and the BDONE behind
# it is read at the generator's finally (#1869) - the path PLAN-turnreuse-eos fixes.  The tokens and the BDONE's
# finish are the builder's (fake_eos): "nonfinite" pins the guard - such a BDONE remembers nothing, as the
# decode loop's does (it raises there before remembering).
FAKE_EOS = r'''import queue, sys, threading, time
args = sys.argv[1:]
slots = int(args[args.index("--batch") + 1]) if "--batch" in args else 0
lines, quit_ = queue.Queue(), threading.Event()
def reader():
    for l in sys.stdin:
        l = l.strip()
        if l == "QUIT":
            quit_.set()
        elif l:
            lines.put(l)
    lines.put(None)
threading.Thread(target=reader, daemon=True).start()
print(f"INFO engine=0.1.50 batch_slots={slots}", flush=True)
print("READY 262144 stop", flush=True)
active = {}
def window():
    for b in sorted(active):
        left, produced = active[b]
        if not left:
            continue
        t = left.pop(0)
        produced += 1
        print(f"BT {b} {t}", flush=True)
        if not left:
            print(f"BDONE {b} {produced} __FINISH__ 1.0", flush=True)
            del active[b]
        else:
            active[b] = [left, produced]
        time.sleep(0.01)
while not quit_.is_set():
    try:
        line = lines.get(timeout=0.02)
    except queue.Empty:
        line = ""
    if line and line.startswith("BGEN "):
        f = line.split()
        print("T 65", flush=True)                                # the admission's own token: 'A'
        print("DONE 1 8 5.0 10.0 length 0 0 0", flush=True)
        active[int(f[1])] = [__TOKENS__, 1]                      # 'B'..'D', then the engine's EOS
        print(f"BADM {f[1]} 1", flush=True)
        continue
    if not line:
        window()
print("bye", flush=True)
'''


def fake_eos(tokens=(66, 67, 68, 248046), finish="stop"):
    """FAKE_EOS with the answer's tokens and the slot's BDONE finish (the default: a reply ending at the
    engine's EOS, <|im_end|> 248046)."""
    return FAKE_EOS.replace("__TOKENS__", repr(list(tokens))).replace("__FINISH__", finish)


SYS = "You are a coding agent. Answer with the tools you have."


class ReplyWords(unittest.TestCase):
    """The comparison a re-rendered reply is measured by: two spellings of one answer agree."""

    def test_the_reasoning_is_out_and_the_whitespace_folded(self):
        shown = {"role": "assistant", "reasoning_content": "Let me think ...\n",
                 "content": "  Here  are\n the   files:  app.py \n "}
        sent = {"role": "assistant", "content": "Here are the files: app.py"}
        self.assertEqual(reply_words(shown), reply_words(sent))
        self.assertEqual(reply_words(sent), "Here are the files: app.py")

    def test_a_tool_call_s_answer_is_the_same_whatever_order_its_arguments_came_in(self):
        opencode = {"role": "assistant", "content": "",
                    "tool_calls": [{"type": "function", "id": "c1",
                                    "function": {"name": "bash", "arguments": '{"command": "ls", "workdir": "."}'}}]}
        hermes = {"role": "assistant",
                  "tool_calls": [{"function": {"name": "bash", "input": {"workdir": ".", "command": "ls"}}}]}
        self.assertEqual(reply_words(opencode), reply_words(hermes))
        self.assertEqual(reply_words(opencode), 'bash({"command": "ls", "workdir": "."})')

    def test_another_answer_does_not_agree(self):
        self.assertNotEqual(reply_words({"role": "assistant", "content": "ls"}),
                            reply_words({"role": "assistant", "content": "ls -la"}))

    def test_the_content_parts_form_reads_as_its_text(self):
        parts = {"role": "assistant", "content": [{"type": "text", "text": "one"}, {"type": "text", "text": "two"}]}
        self.assertEqual(reply_words(parts), reply_words({"role": "assistant", "content": "one two"}))

    def test_a_think_block_quoted_inside_the_answer_is_the_reasoning(self):
        self.assertEqual(reply_words({"role": "assistant", "content": "<think>work</think>done"}),
                         reply_words({"role": "assistant", "content": "done"}))


class TurnReuseRule(unittest.TestCase):
    """The splice rule on its own: what goes back in, and what falls back to the client's own prompt."""

    def setUp(self):
        self.turns = TurnReuse()
        # one answered turn: a prompt of 12 tokens whose last 2 are the generation prompt's, and 4 the engine wrote
        self.messages1 = [{"role": "system", "content": SYS}, {"role": "user", "content": "list the files"}]
        self.ids1 = list(range(100, 112))
        self.gen1 = list(range(200, 204))
        self.turns.remember(self.ids1, self.gen1, 2, self.messages1)
        # the next request: the same history, the reply carried back (spelled its own way), and a new turn
        self.messages2 = self.messages1 + [{"role": "assistant", "content": "app.py\nREADME.md"},
                                           {"role": "user", "content": "thanks"}]
        self.head = list(range(100, 112)) + list(range(300, 320))     # the history and the reply's own spelling
        self.prompt = self.head + list(range(400, 410))               # ... and the new turn after it

    def test_the_engine_s_own_tokens_go_back_in(self):
        out, written = self.turns.splice(self.messages2, self.prompt, self.head, 2)
        self.assertEqual(out, self.ids1 + self.gen1 + self.prompt[len(self.head):])
        self.assertEqual(written, len(self.gen1))            # (the figure the splice line prints: the reply's own)
        self.assertEqual(self.turns.figures()["hits"], 1)

    def test_the_injected_tokens_are_exactly_what_the_engine_generated(self):
        out = self.turns.splice(self.messages2, self.prompt, self.head, 2)[0]
        self.assertEqual(out[len(self.ids1):len(self.ids1) + len(self.gen1)], self.gen1)

    def test_a_history_that_moved_before_the_reply_falls_back(self):
        moved = [{"role": "system", "content": "You are a different agent."}] + self.messages1[1:]
        moved = moved + self.messages2[2:]
        self.assertIsNone(self.turns.splice(moved, self.prompt, self.head, 2))
        self.assertEqual(self.turns.figures()["missed"].get("the history moved"), 1)

    def test_a_message_that_is_no_reply_falls_back(self):
        other = self.messages1 + [{"role": "tool", "content": "app.py"}, {"role": "user", "content": "thanks"}]
        self.assertIsNone(self.turns.splice(other, self.prompt, self.head, 2))
        self.assertEqual(self.turns.figures()["missed"].get("no reply carried back"), 1)

    def test_a_prompt_that_does_not_split_where_the_messages_do_falls_back(self):
        self.assertIsNone(self.turns.splice(self.messages2, self.prompt, self.head + [777], 2))   # not a start of it
        self.assertIsNone(self.turns.splice(self.messages2, self.head, self.head, 2))   # nothing left after the reply
        self.assertEqual(self.turns.figures()["missed"].get("the prompt does not split"), 2)

    def test_a_side_request_s_turn_does_not_hide_the_chat_s(self):
        self.turns.remember([900, 901], [902], 1, [{"role": "user", "content": "a title, please"}])
        out = self.turns.splice(self.messages2, self.prompt, self.head, 2)[0]
        self.assertEqual(out, self.ids1 + self.gen1 + self.prompt[len(self.head):])

    def test_a_record_from_earlier_in_the_chat_is_passed_over(self):
        # the chat moved on two turns since: the reply carried back is not the one right after the remembered
        # history, so splicing at it would drop what came between
        later = self.messages1 + [{"role": "assistant", "content": "app.py"},
                                  {"role": "user", "content": "and the tests?"},
                                  {"role": "assistant", "content": "all green"},
                                  {"role": "user", "content": "thanks"}]
        self.assertIsNone(self.turns.splice(later, self.prompt, self.head, 4))
        self.assertEqual(self.turns.figures()["missed"].get("not the last turn"), 1)

    def test_a_multi_segment_answer_splices_from_the_original_prompt_s_length(self):
        # (REVIEW-RESULT M2: an answer cut into segments - a fair slice, a thinking budget's close - is remembered by
        # the LAST segment's call, whose prompt is the original plus what the earlier segments wrote.  The boundary
        # is the original prompt's length less the generation tail - remember is told it (hist) - not one the
        # extended ids name: the generation prompt is no longer at their end.  A fresh ring: the cut segments
        # remember nothing, so the resumed call's record is the turn's only one.)
        turns = TurnReuse()
        produced = list(range(500, 505))                      # what the earlier segment wrote
        turns.remember(self.ids1 + produced, self.gen1, 2, self.messages1, hist=len(self.ids1))
        out, written = turns.splice(self.messages2, self.prompt, self.head, 2)
        self.assertEqual(out, self.ids1 + produced + self.gen1 + self.prompt[len(self.head):])
        self.assertEqual(written, len(self.gen1))
        self.assertEqual(turns.figures()["hits"], 1)

    def test_a_resumed_call_remembered_without_its_boundary_falls_back(self):
        # the stale boundary M2 describes: the generation tail measured at the END of the extended prompt puts the
        # history check past where the client's spelling starts - the record is refused and the turn re-reads
        turns = TurnReuse()
        produced = list(range(500, 505))
        turns.remember(self.ids1 + produced, self.gen1, 2, self.messages1)   # (no hist: the stale way)
        self.assertIsNone(turns.splice(self.messages2, self.prompt, self.head, 2))
        self.assertEqual(turns.figures()["missed"].get("the history moved"), 1)

    def test_a_verbatim_client_is_not_counted_as_a_hit(self):
        # (REVIEW-RESULT L3: a client that sends the engine's own tokens back unchanged - head is exactly the
        # record's prompt plus its reply - gets the prompt it already had.  The splice changes nothing, prepare
        # keeps the prompt as it is, and the turn is not a hit.)
        turns = TurnReuse()
        turns.remember(self.ids1, self.gen1, 2, self.messages1)
        head = self.ids1 + self.gen1                       # the client kept the engine's own tokens
        prompt = head + list(range(400, 410))              # ... and a new turn after them
        out, written = turns.splice(self.messages2, prompt, head, 2)
        self.assertEqual(out, prompt)                      # the prompt as it was - nothing spliced in
        self.assertEqual(written, len(self.gen1))
        self.assertEqual(turns.figures()["hits"], 0)

    def test_nothing_remembered_falls_back(self):
        turns = TurnReuse()
        self.assertFalse(turns.ready())
        self.assertIsNone(turns.splice(self.messages2, self.prompt, self.head, 2))
        self.assertEqual(turns.figures()["missed"].get("nothing remembered"), 1)

    def test_a_turn_is_not_remembered_without_all_of_it(self):
        turns = TurnReuse()
        for args in (([], self.gen1, 2, self.messages1), (self.ids1, [], 2, self.messages1),
                     (self.ids1, self.gen1, 2, [])):
            turns.remember(*args)
        self.assertFalse(turns.ready())

    def test_forget_empties_it(self):
        self.turns.forget()
        self.assertFalse(self.turns.ready())
        self.assertIsNone(self.turns.splice(self.messages2, self.prompt, self.head, 2))

    def test_the_ring_keeps_only_its_last(self):
        turns = TurnReuse(keep=2)
        for i in range(5):
            turns.remember([i], [i + 10], 0, [{"role": "user", "content": str(i)}])
        self.assertEqual(turns.figures()["kept"], 2)


class StubEngine:
    """An engine with a TurnReuse and nothing else prepare() needs."""

    def __init__(self):
        self.turn_reuse = TurnReuse()
        self.max_context = 262144


class NoTurnsEngine:
    """An engine without a turn log - every engine but the qfn one (REVIEW-RESULT N1)."""

    max_context = 262144


class PrepareSplices(SpliceEnv):
    """The real Service.prepare(), over the real Qwen template and the byte tokenizer: the turn an agent client
    sends back is answered with the engine's own tokens, and the prompt's prefix holds to its last one."""

    def setUp(self):
        super().setUp()
        self.tok = ByteTokenizer()
        self.svc = Service(StubEngine(), self.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        self.svc.engine_kind = "qfn"

    def _turn1(self, reply, tools=None):
        """One answered turn, remembered as the engine would remember it. -> the request's messages."""
        body = {"messages": [{"role": "system", "content": SYS},
                             {"role": "user", "content": "list the files in this folder"}], "max_tokens": 32000}
        msgs, schemas, kw = openai_to_messages(body)
        ids, thinking, max_new = self.svc.prepare(msgs, schemas, kw, 32000)
        tail = len(ids) - len(self.svc.render_ids(msgs, schemas, {**kw, "add_generation_prompt": False}, ""))
        gen = self.tok.encode(reply)
        self.svc.engine.turn_reuse.remember(ids, gen, tail, msgs)
        return msgs, ids, gen

    def _turn2(self, msgs1, back, question="thanks"):
        msgs = msgs1 + [back, {"role": "user", "content": question}]
        ids, thinking, max_new = self.svc.prepare(msgs, None, {}, 32000)
        return msgs, ids

    def test_opencode_s_turn_comes_back_with_the_engine_s_own_tokens(self):
        # opencode: no reasoning_content, the tool call's arguments in another order
        msgs1, ids1, gen1 = self._turn1("app.py\nREADME.md")
        back = {"role": "assistant", "content": "app.py\nREADME.md"}
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            msgs2, ids2 = self._turn2(msgs1, back)
        # the line the card test watches: its second figure is the reply's own token count, not the prompt's
        self.assertIn(f"for the {len(gen1)} the engine wrote", said.getvalue())
        self.assertEqual(self.svc.engine.turn_reuse.figures()["hits"], 1)
        self.assertEqual(ids2[:len(ids1) + len(gen1)], ids1 + gen1)          # the engine's own tokens, in order
        self.assertNotEqual(ids2, self.svc.render_ids(msgs2, None, {}))      # ... and not the client's spelling

    def test_hermes_wraps_the_answer_and_folds_its_whitespace(self):
        msgs1, ids1, gen1 = self._turn1("Here are the files:  app.py  and  README.md")
        back = {"role": "assistant", "content": "<hermes:answer>Here are the files: app.py and README.md"
                                              "</hermes:answer>"}
        msgs2, ids2 = self._turn2(msgs1, back)
        self.assertEqual(self.svc.engine.turn_reuse.figures()["hits"], 1)
        self.assertEqual(ids2[:len(ids1) + len(gen1)], ids1 + gen1)

    def test_a_chat_that_ends_on_the_user_s_own_question_pays_nothing(self):
        ids, _, _ = self.svc.prepare([{"role": "user", "content": "hi"}], None, {}, 64)
        self.assertFalse(self.svc.engine.turn_reuse.ready())
        self.svc.engine.turn_reuse.remember(ids, [7, 8], 1, [{"role": "user", "content": "hi"}])
        msgs = [{"role": "user", "content": "hi"}, {"role": "user", "content": "again"}]
        again, _, _ = self.svc.prepare(msgs, None, {}, 64)
        self.assertEqual(self.svc.engine.turn_reuse.figures()["hits"], 0)
        self.assertEqual(again, self.svc.render_ids(msgs, None, {}))

    def test_a_history_the_client_edited_falls_back_to_its_own_prompt(self):
        msgs1, ids1, gen1 = self._turn1("app.py")
        msgs2, ids2 = self._turn2(msgs1, {"role": "assistant", "content": "app.py"})
        self.assertEqual(self.svc.engine.turn_reuse.figures()["hits"], 1)
        edited = [{"role": "system", "content": "You are a different agent."}] + msgs1[1:]
        edited = edited + [{"role": "assistant", "content": "app.py"}, {"role": "user", "content": "thanks"}]
        ids3, _, _ = self.svc.prepare(edited, None, {}, 32000)
        self.assertEqual(self.svc.engine.turn_reuse.figures()["hits"], 1)         # ... no second hit
        self.assertEqual(ids3, self.svc.render_ids(edited, None, {}))

    def test_the_messages_ride_on_to_the_engine(self):
        msgs1, _, _ = self._turn1("app.py")
        msgs2, _ = self._turn2(msgs1, {"role": "assistant", "content": "app.py"})
        self.assertEqual(self.svc.engine.turn_reuse.ring[-1]["messages"], msgs1)   # what prepare() rendered, and when

    def test_an_engine_without_a_turn_log_carries_no_turn_key(self):
        # (REVIEW-RESULT N1: the feature-OFF path is unchanged - a non-qfn engine's request carries no "_turn"
        #  key at all, so nothing about it differs from before the feature was ported)
        svc = Service(NoTurnsEngine(), self.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        msgs, schemas, kw = openai_to_messages({"messages": [{"role": "user", "content": "hi"}], "max_tokens": 32000})
        svc.prepare(msgs, schemas, kw, 32000)
        self.assertNotIn("_turn", kw)


class QfnTok(ByteTokenizer):
    SPECIALS = ByteTokenizer.SPECIALS + ["<think>", "</think>"]
    special_tokens = {s: 256 + k for k, s in enumerate(SPECIALS)}
    special_ids = {}


class EosTok(ByteTokenizer):
    """ByteTokenizer with the two turn-end tokens at the real engine's ids (serve/qfn_engine.py's EOS_IDS:
    <|endoftext|> 248044, <|im_end|> 248046 - the pack vocabulary's, as the frozen prompt set's commit records):
    the server stops the answer at them (its stop_ids are the specials' single-token encodings), and the engine's
    driver reads the BDONE that follows them when the consumer leaves (#1869) - the path PLAN-turnreuse-eos
    fixes.  (ByteTokenizer's own ids are 256 + the token's position; the engine's EOS_IDS are not.)  Text only:
    `plain` (the image pads' protection) is not supported."""

    ENCODE_IDS = {"<|im_start|>": 256, "<|im_end|>": 248046, "<|endoftext|>": 248044,
                  "<|vision_start|>": 259, "<|image_pad|>": 260, "<|vision_end|>": 261}
    special_tokens = dict(ENCODE_IDS)      # (the same six specials ByteTokenizer has, at these ids)
    special_ids = {"eos": 248046}          # the service's eos_ids: an EOS token is never a "quoted" marker

    def encode(self, text, parse_special=False, plain=()):
        if not parse_special:
            return list(text.encode("utf-8"))
        out, i, n = [], 0, len(text)
        while i < n:
            for s, tid in self.ENCODE_IDS.items():
                if text.startswith(s, i):
                    out.append(tid)
                    i += len(s)
                    break
            else:
                out.extend(text[i].encode("utf-8"))
                i += 1
        return out

    def decode(self, ids, errors="replace"):
        by_id = {v: k for k, v in self.ENCODE_IDS.items()}
        raw = bytearray()
        for t in ids:
            raw += by_id[t].encode() if t in by_id else bytes([t])
        return raw.decode("utf-8", errors=errors)


class Q4EosTok(EosTok):
    """EosTok with the pack's two think tokens at the Qwen4-35B-A3B vocabulary's ids (<think> 248068,
    </think> 248069 - tools/qwen4/test_restore_check.py's record of the pack): the server's think_end_id names
    the close, so the narrowed rule's reply_reasoning_len is live on this tokenizer (PLAN-turnreuse-narrow) -
    a reply carrying the close carries reasoning.  The close is not a stop token (the server's stop_ids are the
    turn-end literals), so the answer runs past it to the EOS as it does on the pack."""

    ENCODE_IDS = dict(EosTok.ENCODE_IDS, **{"<think>": 248068, "</think>": 248069})
    special_tokens = dict(ENCODE_IDS)


class EngineRemembers(SpliceEnv):
    """The real StrataEngine, behind a fake engine that speaks the batch protocol: a turn answered by a slot is
    remembered by its tokens, and the next request of that conversation splices."""

    def _engine(self, script_src=FAKE):
        tmp = tempfile.TemporaryDirectory()
        script = Path(tmp.name) / "fake_strata.py"
        script.write_text(script_src, encoding="utf-8")
        real = qe.subprocess.Popen
        with mock.patch.object(qe.subprocess, "Popen",
                               lambda cmd, **kw: real([sys.executable, str(script), *cmd[1:]], **kw)):
            engine = qe.StrataEngine("strata", ["--batch", "2"])
        return engine, tmp

    def test_a_turn_a_slot_answered_is_remembered_and_the_next_one_splices(self):
        engine, tmp = self._engine()
        tok = QfnTok()
        svc = Service(engine, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.engine_kind = "qfn"
        svc.fifo.set_capacity(2)
        try:
            with engine.slot_cv:
                engine.slot_busy[0] = True          # not alone: the request goes to a batch slot, not the main context
            body = {"messages": [{"role": "system", "content": SYS},
                                 {"role": "user", "content": "list the files"}], "max_tokens": 32000}
            msgs, schemas, kw = openai_to_messages(body)
            ids, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
            self.assertFalse(engine.turn_reuse.ready())               # nothing remembered before the first turn
            self.assertEqual(kw.get("_turn"), msgs)               # (the handler rides it on to the engine as it does)
            body = {**body, "_turn": kw.get("_turn"), "_gen_tail": kw.get("_gen_tail")}
            out = openai_collect(openai_chunks(svc, body, ids, thinking, schemas, max_new, threading.Event()))
            said = out["choices"][0]["message"]
            self.assertEqual(said.get("content") or said.get("reasoning_content"), "ABCDE")   # T 65 then BT 66..69
            self.assertTrue(engine.turn_reuse.ready())                # ... and the turn is remembered
            self.assertEqual(engine.turn_reuse.figures()["kept"], 1)
            rec = engine.turn_reuse.ring[-1]
            self.assertEqual(rec["ids"], ids)                    # the prompt as it was sent
            self.assertEqual(rec["gen"], [65, 66, 67, 68, 69])   # every token the slot wrote
            # the client sends it back re-rendered: no reasoning, the whitespace folded - and what follows the
            # reply is a tool result, not a new user turn: a tool-call loop continuing (PLAN-turnreuse-narrow -
            # the template keeps the reply's reasoning here, so the splice fires; QfnTok names an end-of-thinking
            # token, so the narrowed rule is live on this tokenizer, and a user turn here would refuse it)
            back = {"role": "assistant", "content": "ABCDE"}
            msgs2 = msgs + [back, {"role": "tool", "tool_call_id": "c1", "content": "app.py"}]
            ids2, thinking2, max_new2 = svc.prepare(msgs2, schemas, {}, 32000)
            self.assertEqual(engine.turn_reuse.figures()["hits"], 1)
            rec = list(engine.turn_reuse.ring[-1]["ids"])
            self.assertEqual(ids2[:len(rec)], rec)               # the remembered prompt, token for token
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_a_resumed_call_is_remembered_from_the_original_prompt_s_length(self):
        # (REVIEW-RESULT M2: a call that goes on after an earlier segment - a fair slice, a thinking budget's close -
        # is remembered by the prompt it ran on, the original plus what the segment before wrote.  The server names
        # the original's length (_resumed_sampling's hist -> _turn_hist), and the record's boundary is that less the
        # generation tail: measured at the extended prompt's end it would overestimate by the earlier segment.)
        engine, tmp = self._engine()
        tok = QfnTok()
        svc = Service(engine, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.engine_kind = "qfn"
        try:
            with engine.slot_cv:
                engine.slot_busy[0] = True          # not alone: the request goes to a batch slot, not the main context
            body = {"messages": [{"role": "system", "content": SYS},
                                 {"role": "user", "content": "list the files"}], "max_tokens": 32000}
            msgs, schemas, kw = openai_to_messages(body)
            ids, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
            produced = [10, 11, 12]                 # what an earlier segment of the answer wrote
            smp = {"_turn": msgs, "_gen_tail": kw.get("_gen_tail"), "_turn_hist": len(ids)}
            list(engine.generate(ids + produced, 32000, smp, threading.Event()))
            rec = engine.turn_reuse.ring[-1]
            self.assertEqual(rec["ids"], ids + produced)               # the prompt the call ran on
            self.assertEqual(rec["hist"], len(ids) - (kw.get("_gen_tail") or 0))   # the original's length less the tail
            self.assertEqual(rec["gen"], [65, 66, 67, 68, 69])         # this call's own tokens
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_a_restart_empties_the_records(self):
        engine, tmp = self._engine()
        try:
            engine.turn_reuse.remember([1, 2], [3], 0, [{"role": "user", "content": "hi"}])
            self.assertTrue(engine.turn_reuse.ready())
            # (REVIEW-RESULT N2: restart the engine for real - restart() ends the process and runs __init__ again,
            #  which empties the records: a new engine process holds nothing, so there is nothing to reuse.  The
            #  fake engine's Popen is re-applied for the restart's respawn, as it was for the first start.)
            script = Path(tmp.name) / "fake_strata.py"
            real = qe.subprocess.Popen
            with mock.patch.object(qe.subprocess, "Popen",
                                   lambda cmd, **kw: real([sys.executable, str(script), *cmd[1:]], **kw)):
                engine.restart()
            self.assertFalse(engine.turn_reuse.ready())
            self.assertEqual(engine.turn_reuse.figures()["kept"], 0)
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_a_reply_that_ends_at_the_stop_token_is_remembered_too(self):
        # (PLAN-turnreuse-eos: the ordinary end of a completed reply - the engine's EOS - is where the consumer
        #  stops the answer and leaves (server.py's stop-token break), and the BDONE behind it is read at the
        #  generator's finally (#1869).  The record must be made there too: before, only the decode loop's BDONE
        #  branch remembered, so an EOS-ended reply was never spliced - no "the engine's own" line in any run
        #  (mac-note-0321).)
        engine, tmp = self._engine(fake_eos())
        tok = EosTok()
        svc = Service(engine, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.engine_kind = "qfn"
        svc.fifo.set_capacity(2)
        try:
            with engine.slot_cv:
                engine.slot_busy[0] = True          # not alone: the request goes to a batch slot, not the main context
            body = {"messages": [{"role": "system", "content": SYS},
                                 {"role": "user", "content": "list the files"}], "max_tokens": 32000}
            msgs, schemas, kw = openai_to_messages(body)
            ids, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
            self.assertFalse(engine.turn_reuse.ready())               # nothing remembered before the first turn
            body = {**body, "_turn": kw.get("_turn"), "_gen_tail": kw.get("_gen_tail")}
            out = openai_collect(openai_chunks(svc, body, ids, thinking, schemas, max_new, threading.Event()))
            # the consumer stopped at the stop token: the answer ended "stop", and the finally read the BDONE
            # behind it (the slot's figures, #1869 - the same BDONE the record is made from)
            self.assertEqual(engine.last.get("finish"), "stop")
            self.assertTrue(engine.turn_reuse.ready(),
                            "the reply ended at the stop token and was never remembered (PLAN-turnreuse-eos)")
            rec = engine.turn_reuse.ring[-1]
            self.assertEqual(rec["ids"], ids)                    # the prompt as it was sent
            self.assertEqual(rec["gen"], [65, 66, 67, 68, 248046])   # every token the slot wrote, the EOS included
            # the client sends the reply back re-rendered: the next request splices the engine's own tokens in
            back = {"role": "assistant", "content": "ABCD"}
            msgs2 = msgs + [back, {"role": "user", "content": "thanks"}]
            ids2, thinking2, max_new2 = svc.prepare(msgs2, schemas, {}, 32000)
            self.assertEqual(engine.turn_reuse.figures()["hits"], 1)
            self.assertEqual(ids2[:len(rec["ids"]) + len(rec["gen"])], rec["ids"] + rec["gen"])
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_a_reply_whose_bdone_says_nonfinite_is_not_remembered(self):
        # (the guard's other side, mirroring the decode loop: a BDONE that says the engine dropped the slot's
        #  state (#879) remembers nothing - the request's figures still take the BDONE, and the reply stands as
        #  the client got it)
        engine, tmp = self._engine(fake_eos(finish="nonfinite"))
        tok = EosTok()
        svc = Service(engine, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.engine_kind = "qfn"
        svc.fifo.set_capacity(2)
        try:
            with engine.slot_cv:
                engine.slot_busy[0] = True          # not alone: the request goes to a batch slot, not the main context
            body = {"messages": [{"role": "system", "content": SYS},
                                 {"role": "user", "content": "list the files"}], "max_tokens": 32000}
            msgs, schemas, kw = openai_to_messages(body)
            ids, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
            body = {**body, "_turn": kw.get("_turn"), "_gen_tail": kw.get("_gen_tail")}
            openai_collect(openai_chunks(svc, body, ids, thinking, schemas, max_new, threading.Event()))
            self.assertEqual(engine.last.get("finish"), "nonfinite")    # (the finally did read the BDONE)
            self.assertFalse(engine.turn_reuse.ready())                 # ... and it remembered nothing
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    # (PLAN-turnreuse-narrow: the narrowed rule, on the fake engine's replies.  The slot's answer carries the
    #  pack's close (Q4EosTok's </think>, 248069) after its reasoning, so the record's reply is reasoned and the
    #  rule is live: REASONED_TOKENS below are the gen tokens before the close.)
    REASONED_TOKENS = (66, 248069, 67, 68, 248046)     # 'B', the close, 'C', 'D', the engine's EOS

    def _turn1_reasoned(self):
        """One turn answered by the fake slot whose reply carries reasoning: the slot writes 'A' (the admission's
        own token), 'B', closes the block (248069), then 'C' 'D' and the engine's EOS - the client sends the reply
        back without its reasoning (opencode's shape).  -> (engine, tmp, svc, the request's messages, the prompt as
        sent, the record), the turn remembered by the engine's BDONE as any turn's is."""
        engine, tmp = self._engine(fake_eos(tokens=self.REASONED_TOKENS))
        tok = Q4EosTok()
        svc = Service(engine, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.engine_kind = "qfn"
        svc.fifo.set_capacity(2)
        with engine.slot_cv:
            engine.slot_busy[0] = True          # not alone: the request goes to a batch slot, not the main context
        body = {"messages": [{"role": "system", "content": SYS},
                             {"role": "user", "content": "list the files"}], "max_tokens": 32000}
        msgs, schemas, kw = openai_to_messages(body)
        ids, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
        body = {**body, "_turn": kw.get("_turn"), "_gen_tail": kw.get("_gen_tail")}
        out = openai_collect(openai_chunks(svc, body, ids, thinking, schemas, max_new, threading.Event()))
        said = out["choices"][0]["message"]
        self.assertEqual(said.get("content"), "CD")                  # the answer, after the close
        self.assertEqual(said.get("reasoning_content"), "AB")        # ... and the reasoning before it
        return engine, tmp, svc, msgs, ids, engine.turn_reuse.ring[-1]

    def test_a_tool_call_loop_splices_a_reply_that_reasoned(self):
        # (PLAN-turnreuse-narrow: the tool-call loop is where the narrowed splice still fires - no user message
        #  follows the carried reply, the template would KEEP its reasoning there, so the engine's own tokens go
        #  back in, reasoning included, and the rule's own figure (reasoning) counts them.)
        engine, tmp, svc, msgs, ids, rec = self._turn1_reasoned()
        try:
            self.assertEqual(rec["gen"], [65, 66, 248069, 67, 68, 248046])
            back = {"role": "assistant", "content": "CD"}          # the client's spelling: the reasoning out
            msgs2 = msgs + [back, {"role": "tool", "tool_call_id": "c1", "content": "app.py"}]
            ids2, thinking2, max_new2 = svc.prepare(msgs2, None, {}, 32000)
            fig = engine.turn_reuse.figures()
            self.assertEqual(fig["hits"], 1)
            self.assertEqual(ids2[:len(rec["ids"]) + len(rec["gen"])], rec["ids"] + rec["gen"])
            self.assertEqual(fig["reasoning"], 2)                        # the reply's reasoning tokens, back in
            self.assertEqual(fig["saved"], len(rec["ids"]) + len(rec["gen"]))
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_a_new_user_turn_does_not_splice_a_reply_that_reasoned(self):
        # (PLAN-turnreuse-narrow: a new user turn after the carried reply - the template drops the reply's
        #  reasoning there - is passed over: the plain render follows, the engine re-reads from there, as trained,
        #  and the pass-over is counted by the reason.)
        engine, tmp, svc, msgs, ids, rec = self._turn1_reasoned()
        try:
            back = {"role": "assistant", "content": "CD"}
            msgs2 = msgs + [back, {"role": "user", "content": "thanks"}]
            ids2, thinking2, max_new2 = svc.prepare(msgs2, None, {}, 32000)
            fig = engine.turn_reuse.figures()
            self.assertEqual(fig["hits"], 0)
            self.assertEqual(fig["missed"].get("a new user turn follows"), 1)
            self.assertEqual(ids2, svc.render_ids(msgs2, None, {}))       # the plain render, exactly
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_reasoning_never_reappears_after_a_user_message(self):
        # (the narrowed rule's promise, on the reply's own tokens: what the engine wrote for the reply - the
        #  reasoning before the close and the close itself - goes nowhere in the new prompt.  The prompt is the
        #  template's own render of the client's spelling, where the carried reply has no reasoning at all (its
        #  think block, when the template writes one, is empty), so nothing the engine made can be in it.)
        engine, tmp, svc, msgs, ids, rec = self._turn1_reasoned()
        try:
            back = {"role": "assistant", "content": "CD"}
            msgs2 = msgs + [back, {"role": "user", "content": "thanks"}]
            ids2, thinking2, max_new2 = svc.prepare(msgs2, None, {}, 32000)
            self.assertEqual(ids2, svc.render_ids(msgs2, None, {}))       # the plain render, exactly
            span = rec["ids"] + rec["gen"]
            self.assertNotEqual(ids2[:len(span)], span)                   # the engine's reply block: not there
            self.assertEqual(engine.turn_reuse.figures()["hits"], 0)
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()

    def test_accumulation_over_five_turns_keeps_the_plain_render_except_in_a_loop(self):
        # (PLAN-turnreuse-narrow: the pile-up the narrowing is for.  Five turns, each carrying the last reply back
        #  with a new user turn after it: the template drops the reply's reasoning there, the splice is passed
        #  over, and every prompt is the plain render's - the same length turn after turn, nothing accumulating,
        #  all five turns kept in the ring.  A tool-call loop is the one exception: the template keeps the
        #  reasoning there, the engine's own tokens go back in, and the prompt is the engine's own - not the
        #  plain render's.)
        engine, tmp = self._engine(fake_eos(tokens=self.REASONED_TOKENS))
        tok = Q4EosTok()
        svc = Service(engine, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.engine_kind = "qfn"
        svc.fifo.set_capacity(2)
        try:
            with engine.slot_cv:
                engine.slot_busy[0] = True
            chat = [{"role": "system", "content": SYS}, {"role": "user", "content": "list the files"}]
            for _ in range(5):
                body = {"messages": chat, "max_tokens": 32000}
                msgs, schemas, kw = openai_to_messages(body)
                ids, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
                self.assertEqual(ids, svc.render_ids(msgs, None, {}))     # the plain render: nothing accumulated
                body = {**body, "_turn": kw.get("_turn"), "_gen_tail": kw.get("_gen_tail")}
                out = openai_collect(openai_chunks(svc, body, ids, thinking, schemas, max_new, threading.Event()))
                said = out["choices"][0]["message"]
                chat = chat + [{"role": "assistant", "content": said["content"]},
                               {"role": "user", "content": "and then?"}]
            self.assertEqual(engine.turn_reuse.figures()["kept"], 5)      # ... and all five turns are remembered
            loop = chat[:-1] + [{"role": "tool", "tool_call_id": "c1", "content": "app.py"}]   # the last reply,
            body = {"messages": loop, "max_tokens": 32000}                #  carried back into a tool-call loop
            msgs, schemas, kw = openai_to_messages(body)
            ids_loop, thinking, max_new = svc.prepare(msgs, schemas, kw, 32000)
            rec = engine.turn_reuse.ring[-1]
            fig = engine.turn_reuse.figures()
            self.assertEqual(fig["hits"], 1)                              # the loop's is the first hit
            self.assertEqual(ids_loop[:len(rec["ids"]) + len(rec["gen"])], rec["ids"] + rec["gen"])
            self.assertNotEqual(ids_loop, svc.render_ids(msgs, None, {}))  # ... the engine's own, not the plain
            self.assertEqual(fig["reasoning"], 2)
            self.assertEqual(fig["saved"], len(rec["ids"]) + len(rec["gen"]))
            self.assertEqual(fig["missed"].get("a new user turn follows"), 4)   # turns two to five, passed over
        finally:
            try:
                engine.unload()
            except Exception:
                pass
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
