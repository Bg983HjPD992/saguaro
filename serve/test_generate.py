"""serve/test_generate.py - the pin for PLAN-p11-server-split-e (serve/generate.py out of serve/server.py):
one request's turn through a fake engine - thinking on, a loop the guard closes, a tool call - its emitted
stream pinned byte for byte against serve/fixtures/generate_golden.json, recorded from the tree BEFORE the
move (scratch/gen_generate_golden.py, pre-move; the fixture is the pin - a diff means the move changed what
the server emits).  Pinned per scenario: the whole stream (every event's kind, text, completeness and call
name/arguments, every done), the engine calls the server made (each call's prompt length, limit and sampling
- the resumed calls' sampling is _resumed_sampling's and the loop guard's own), and the loop guard's counts.

The fair-read pause-resume path (SAGUARO_FAIR_READ_S) has its own test too: the move to serve/generate.py
broke exactly that path - the moved `sliced` called `fair_read_yield_seconds` without the lazy import
carrying it (REVIEW-RESULT's F1, a NameError mid-request, and no test covered it) - so it drives
generate.sliced through a paused read and its resume.

    python -m unittest serve.test_generate -v

CPU only: the tree's own qwen3 template, the byte tokenizer, a stub engine; no GPU, no engine, no card.
"""
from __future__ import annotations

import contextlib
import io
import itertools
import json
import os
import sys
import threading
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve import generate  # noqa: E402
from serve.frontend import ChatTemplate  # noqa: E402
from serve.server import IM_END, ByteTokenizer, Service  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "serve/fixtures/generate_golden.json"

READ_FILE = {"name": "read_file", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}}}
CALL = "<tool_call>read_file<arg_key>path</arg_key><arg_value>/src/main.py</arg_value></tool_call>"
BLOCK = "1017, 245, 26, 100, 47, 187, "


class Tok(ByteTokenizer):
    SPECIALS = ByteTokenizer.SPECIALS + ["<think>", "</think>"]


class TurnEngine:
    """A fake engine for the pin, continued from wherever the prompt says it got to (the first prompt + what was
    written, as the server's resumed calls send it), recording every call: (prompt, max_new, sampling).  Two
    shapes: `script` - the answer's ids once, then the end;  `head`/`block` - the head, then the block again and
    again (a loop the guard must deal with), and once the prompt holds `think_end` (the guard's close, or the
    model's own), `answer` and the end."""

    def __init__(self, tok, script=None, head=None, block=None, answer=None, think_end=None):
        self.tok, self.max_context = tok, 1 << 20
        self.end = tok.encode(IM_END, parse_special=True)
        enc = lambda s: tok.encode(s, parse_special=True) if s is not None else None   # noqa: E731
        self.script, self.head, self.block, self.answer = enc(script), enc(head), enc(block), enc(answer)
        self.think_end = think_end
        self.base = None
        self.calls: list[tuple[list[int], int, dict]] = []

    def _at(self, k):
        return self.head[k] if k < len(self.head) else self.block[(k - len(self.head)) % len(self.block)]

    def generate(self, ids, max_new, sampling, cancel, embeddings=None):
        self.calls.append((list(ids), max_new, dict(sampling or {})))
        if self.base is None:
            self.base = list(ids)
        written = ids[len(self.base):]
        if self.script is not None:
            out = self.script[len(written):] + self.end
        elif self.think_end is not None and self.think_end in written:
            out = self.answer + self.end
        else:
            out = (self._at(len(written) + i) for i in itertools.count())
        for i, t in enumerate(out):
            if i >= max_new or cancel.is_set():
                return
            yield t


def drive(engine, thinking, tools, max_new, sampling=None, prompt="go"):
    """One turn through the Service: svc.run's whole stream, the engine's calls, the guard's counts."""
    svc = Service(engine, engine.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
    ids = svc.tok.encode(prompt)
    stream = []
    for kind, val in svc.run(ids, thinking, tools, max_new, dict(sampling or {}), threading.Event()):
        if kind == "event":
            entry = {"kind": "event", "event_kind": val.kind, "text": val.text, "complete": val.complete}
            if val.call is not None:
                entry["call"] = {"name": val.call.name, "arguments": val.call.arguments}
            stream.append(entry)
        else:
            stream.append({"kind": kind, "value": val})
    return {"stream": stream,
            "calls": [{"prompt_len": len(p), "max_new": n, "sampling": s} for p, n, s in engine.calls],
            "loop_guard_counts": dict(svc.loop_guard_counts)}


def scenario_thinking_close_tool_call():
    """The plan's one turn: thinking on; the model loops in the thinking (the guard penalises, then closes it);
    the answer is a tool call."""
    tok = Tok()
    think_end = tok.encode("</think>", parse_special=True)[0]
    engine = TurnEngine(tok, head="I need to list them:\n", block=BLOCK,
                        answer="\n\n" + CALL, think_end=think_end)
    return drive(engine, True, [READ_FILE], 3000)


def scenario_tool_call():
    """A plain turn without the loop: thinking off, the answer a tool call."""
    tok = Tok()
    engine = TurnEngine(tok, script="Reading the file.\n" + CALL)
    return drive(engine, False, [READ_FILE], 3000)


class ThePin(unittest.TestCase):
    """Every scenario's recorded output, byte for byte against the golden recorded from the pre-move tree."""

    def setUp(self):
        self.assertTrue(GOLDEN.is_file(), f"{GOLDEN} missing - record it from the pre-move tree first")
        self.golden = json.loads(GOLDEN.read_text(encoding="utf-8"))

    def test_thinking_on_a_guard_close_a_tool_call(self):
        self.assertEqual(scenario_thinking_close_tool_call(), self.golden["thinking_close_tool_call"])

    def test_a_tool_call_turn(self):
        self.assertEqual(scenario_tool_call(), self.golden["tool_call"])

    def test_the_turns_really_exercise_the_paths(self):
        """The scenarios are what they say - the golden is not a comparison against nothing."""
        a = scenario_thinking_close_tool_call()
        kinds = [e.get("event_kind") for e in a["stream"] if e["kind"] == "event"]
        self.assertIn("reasoning", kinds)                       # (thinking on: the reasoning goes out)
        calls = [e for e in a["stream"] if e["kind"] == "event" and e.get("event_kind") == "tool_call"]
        self.assertTrue(calls and calls[0]["complete"], calls)   # (the answer's tool call)
        self.assertEqual(calls[0]["call"], {"name": "read_file", "arguments": {"path": "/src/main.py"}})
        done = [e for e in a["stream"] if e["kind"] == "done"][0]["value"]
        self.assertEqual(done["finish"], "stop")
        self.assertGreater(done["reasoning_tokens"], 0)
        self.assertEqual(a["loop_guard_counts"]["detected"], 3)          # two penalties, then the close
        self.assertEqual(a["loop_guard_counts"]["thinking_closed"], 1)
        self.assertEqual(len(a["calls"]), 4)
        self.assertTrue(a["calls"][-1]["sampling"].get("repetition_penalty"))   # the close's resumed call
        self.assertTrue(a["calls"][-1]["sampling"].get("_turn_hist"))           # _resumed_sampling's boundary
        b = scenario_tool_call()
        self.assertEqual(len(b["calls"]), 1)
        self.assertEqual(b["loop_guard_counts"]["detected"], 0)
        done_b = [e for e in b["stream"] if e["kind"] == "done"][0]["value"]
        self.assertEqual(done_b["finish"], "stop")


class FairReadEngine:
    """A multi engine that keeps a stopped read: its first call is the prompt read - a read tick (None), then
    another past SAGUARO_FAIR_READ_S - with the read's progress in `_tls.pp` like the drivers report it; a request
    waits behind it, so the read pauses there and the engine keeps what it read.  The second call is the resumed
    answer.  `started` says the request it paused for went on at once (the yield wait ends without a heartbeat)."""

    multi = 1
    can_pause = True

    def __init__(self):
        self.last = None
        self.paused = False
        self.calls = []
        self._tls = types.SimpleNamespace(pp=[40, 100])   # a read in progress: 40 of 100 prompt tokens

    def generate(self, ids, max_new, sampling, cancel, embeddings=None):
        self.calls.append((list(ids), max_new, dict(sampling or {})))
        if len(self.calls) == 1:
            yield None                       # the first read tick: arms the fair-read timer
            time.sleep(0.02)                 # past SAGUARO_FAIR_READ_S (0.01): the next tick pauses
            yield None                       # the second read tick: the pause fires on it
            return
        for t in (5, 6, 7, 8):
            yield t
        self.last = {"finish": "stop"}

    def waiting_behind(self, timeout):
        return [object()]                    # a request waits behind the read

    def pause(self, keep=None):
        self.paused = True

    def started(self, pending):
        return True                          # it went on at once: the engine takes it up ahead of them


class FairReadFifo:
    """No step-aside and nothing else in the line: the pause is the fair read's own, and the place comes straight
    back (the request it paused for has started)."""

    def waiting(self):
        return 0

    def step_aside(self, prio):
        return False

    def yield_place(self, units, priority, tag):
        return object()

    def wait_turn(self, place, timeout):
        return True

    def leave(self, place):
        pass


class FairReadStat:
    """The request's live figures as sliced reads them: a normal-priority read, at the engine."""

    prio = 1
    fifo_prio = 1
    at_engine = True
    had_to_wait = False

    def clear(self):
        pass


class FairReadPauseResume(unittest.TestCase):
    """SAGUARO_FAIR_READ_S (docs/DIVERGENCE.md:699, upstream PR #144's): a prompt read that long with a request
    waiting behind it pauses at the engine's next chunk - the engine keeps what it read - and goes on once that
    request has started.  The move to serve/generate.py broke exactly this path (REVIEW-RESULT's F1: the moved
    `sliced` called `fair_read_yield_seconds` without the lazy import carrying it - a NameError mid-request, on
    any server running the feature, and no test covered it), so this drives generate.sliced through the pause and
    the resume: the stream completes, the engine paused, and the resumed call carries _resumed_sampling's
    _turn_hist."""

    ENV = ("SAGUARO_FAIR_SLICE_S", "SAGUARO_FAIR_READ_S", "SAGUARO_FAIR_READ_YIELD_S")

    def setUp(self):
        self.env = {k: os.environ.get(k) for k in self.ENV}
        os.environ["SAGUARO_FAIR_SLICE_S"] = "0"
        os.environ["SAGUARO_FAIR_READ_S"] = "0.01"         # the read pauses past this
        os.environ["SAGUARO_FAIR_READ_YIELD_S"] = "0.25"   # (the yield wait ends at once: started() says True)

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_the_pause_resumes_without_a_name_error(self):
        engine = FairReadEngine()
        svc = types.SimpleNamespace()
        svc.engine = engine
        svc.status_lock = threading.Lock()
        svc.status = {"busy": False, "queued": 0, "phase": "reading the prompt", "prompt_tokens": 0,
                      "started": 0.0, "tool": None, "tail": "", "max_tokens": 0, "generated": 0}
        svc.active = 1
        svc.stopping = False
        svc.fifo = FairReadFifo()
        svc._wall_tick = lambda: None
        svc.touch_telemetry = lambda: None
        svc._resumed_sampling = generate.resumed_sampling
        svc._read_position = lambda: [40, 100]   # (R122's read tick sees it; the fifo says no step-aside)
        ids = [11, 22, 33]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            stream = list(generate.sliced(svc, ids, 10, None, threading.Event(), None, [True, True],
                                          FairReadStat(), None))
        said = buf.getvalue()
        self.assertEqual(stream, [None, None, 5, 6, 7, 8])   # two read heartbeats, then the resumed answer
        self.assertIn("fair read: 40 of 100 prompt tokens read, paused for 1 waiting request(s)", said)
        self.assertIn("fair slice: 0 tokens written, the engine goes to the next request", said)
        self.assertTrue(engine.paused)
        self.assertEqual(len(engine.calls), 2)
        self.assertEqual(engine.calls[0][0], ids)
        self.assertEqual(engine.calls[1][0], ids)                       # the resumed call: the prompt, nothing written
        self.assertEqual(engine.calls[1][2], {"_turn_hist": len(ids)})   # _resumed_sampling's boundary


if __name__ == "__main__":
    unittest.main()