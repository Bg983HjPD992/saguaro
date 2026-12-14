"""serve/test_streaming_parity.py - the R5 port's parity gate, landed (PLAN-port-serve-perf-r5 step 3): the
#2255/#2541/#2542 patterns' invariant on our shapes - a reply streamed in any piece size assembles the same final
message as feeding it whole, per dialect, and the collectors merge the same pieces into the same message.  The
parsers' parts accumulators, the fast paths and the hoisted holds/encoders must not change one character of what a
client assembles from the deltas: the event granularity does vary with the piece size (a 1-character feed emits a
1-character event), the joined text, the calls and the streamed arguments' JSON do not.  The markup is the existing
suites' own (imported from them), so this pins the same shapes they pin, across piece sizes they do not sweep.

    python -m unittest serve.test_streaming_parity -v
"""
from __future__ import annotations

import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve.frontend import Event, OutputParser, ToolCall  # noqa: E402
from serve.responses import response_events  # noqa: E402
from serve.server import anthropic_collect, openai_collect  # noqa: E402
from serve.test_deepseek_tool_block import call as dsml_call  # noqa: E402
from serve.test_ernie55 import CALL as ERNIE_CALL, CLOSE as ERNIE_CLOSE, OPEN as ERNIE_OPEN, \
    TOOLS as ERNIE_TOOLS  # noqa: E402
from serve.test_inkling2_frontend import END, EOS, MODEL, TEXT, THINK, call as ik_call  # noqa: E402
from serve.test_minimax_frontend import TOOLS as MM_TOOLS, Parser as MM  # noqa: E402
from serve.test_tools import GLM, GLM_ARGS, TOOLS as GLM_TOOLS  # noqa: E402

STEPS = (1, 2, 3, 5, 7, 11, 64)
DSML_COMMAND = "echo hi | wc -l"
IK_ARGS = {"path": "a.txt", "content": "line1\nline2"}
MM_ARGS = {"city": "Paris <Île>", "days": 3, "opts": {"unit": "c", "hourly": True}, "tags": ["a", 2]}


def assembled(out, step=None, **kw):
    """The message a client assembles from `out` fed whole (step=None) or `step` characters at a time: the joined
    reasoning and content, the calls, and the streamed arguments as the JSON object they parse to.  (MiniMax streams
    a value's "<" as \\u003c piece by piece and raw when whole - the same JSON either way, as before the port; the
    parsers' event granularity varies with the piece size by design, the assembled message does not.)"""
    p = OutputParser(**kw)
    evs = []
    if step is None:
        evs += p.feed(out)
    else:
        for i in range(0, len(out), step):
            evs += p.feed(out[i:i + step])
    evs += p.finish()
    streamed = "".join(e.text for e in evs if e.kind == "tool_args")
    return ("".join(e.text for e in evs if e.kind == "reasoning"),
            "".join(e.text for e in evs if e.kind == "content"),
            [(e.call.name, e.call.arguments, e.complete) for e in evs if e.kind == "tool_call"],
            json.loads(streamed) if streamed else None)


class DialectParity(unittest.TestCase):
    """The deltas out == the final message, per dialect: whole and every piece size assemble the same."""

    def sweep(self, out, want, **kw):
        self.assertEqual(assembled(out, None, **kw), want)
        for step in STEPS:
            with self.subTest(step=step):
                self.assertEqual(assembled(out, step, **kw), want)

    def test_glm(self):
        self.sweep("Let me look.</think>\n\nChecking." + GLM,
                   ("Let me look.", "Checking.", [("get_weather", GLM_ARGS, True)], GLM_ARGS),
                   thinking=True, tools=GLM_TOOLS, stream_tools=True)

    def test_dsml(self):
        self.sweep(dsml_call(DSML_COMMAND),
                   ("", "", [("bash", {"command": DSML_COMMAND}, True)], {"command": DSML_COMMAND}),
                   thinking=False, stream_tools=True, dsml=True)

    def test_minimax(self):
        self.sweep("<mm:think>Let me look it up.</mm:think>Checking." + MM.CALL,
                   ("Let me look it up.", "Checking.", [("get_weather", MM_ARGS, True)], MM_ARGS),
                   thinking=True, tools=MM_TOOLS, stream_tools=True, minimax=True)

    def test_inkling(self):
        self.sweep(MODEL + THINK + "Plan." + END + MODEL + TEXT + "Answer." + END
                   + ik_call("write", IK_ARGS) + EOS,
                   ("Plan.", "Answer.", [("write", IK_ARGS, True)], IK_ARGS),
                   thinking=True, stream_tools=True, inkling=True)

    def test_ernie(self):
        self.sweep(ERNIE_OPEN + "Plan." + ERNIE_CLOSE + "Answer." + ERNIE_CALL,
                   ("Plan.", "Answer.", [("get_weather", {"city": "Lyon"}, True)], {"city": "Lyon"}),
                   thinking=True, tools=[t["function"] for t in ERNIE_TOOLS], stream_tools=True, ernie=True)


def _oai(delta, finish=None, logprobs=None, **top):
    """One chat.completion.chunk: `delta` the piece, `finish` the last chunk's finish_reason."""
    c = {"id": "chatcmpl-1", "object": "chat.completion.chunk", "created": 7, "model": "test-model",
         "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
         "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5}}
    if logprobs is not None:
        c["choices"][0]["logprobs"] = logprobs
    c.update(top)
    return c


class OpenaiCollectParity(unittest.TestCase):
    """#2542 on our collector: the streamed pieces - name once, arguments in many, two calls interleaved, heartbeats
    and the server's extras between them - merge into the same message as the whole chunks."""

    ARG = json.dumps({"city": "Paris", "note": "a very long note " * 200})

    def test_pieces_merge_into_the_whole(self):
        text, reasoning = "Paris is 21 degrees. " * 40, "Let me think. " * 30
        streamed = [_oai({"reasoning_content": reasoning[i:i + 7]}) for i in range(0, len(reasoning), 7)]
        streamed += [_oai({"content": text[i:i + 11]}) for i in range(0, len(text), 11)]
        streamed += [_oai({"tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                           "function": {"name": "get_weather", "arguments": self.ARG[:5]}}]})]
        streamed += [_oai({"tool_calls": [{"index": 0, "function": {"arguments": self.ARG[i:i + 13]}}]})
                     for i in range(5, len(self.ARG), 13)]
        streamed += [_oai({}, finish="stop")]
        whole = [_oai({"reasoning_content": reasoning, "content": text,
                       "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                       "function": {"name": "get_weather", "arguments": self.ARG}}]}),
                  _oai({}, finish="stop")]
        got = openai_collect(streamed)
        self.assertEqual(got, openai_collect(whole))
        msg = got["choices"][0]["message"]
        self.assertEqual(msg["content"], text)
        self.assertEqual(msg["reasoning_content"], reasoning)
        self.assertEqual(msg["tool_calls"][0]["function"]["arguments"], self.ARG)

    def test_two_calls_merge_by_index(self):
        a, b = json.dumps({"q": "alpha " * 100}), json.dumps({"q": "beta " * 100})
        chunks = []
        for i in range(0, max(len(a), len(b)), 9):
            tcs = []
            for index, cid, name, arg in ((0, "call_a", "first", a), (1, "call_b", "second", b)):
                fn = {"name": name, "arguments": arg[i:i + 9]} if i == 0 else {"arguments": arg[i:i + 9]}
                tcs.append({"index": index, "id": cid, "type": "function", "function": fn})
            chunks.append(_oai({"tool_calls": tcs}))
        chunks.append(_oai({}, finish="stop"))
        msg = openai_collect(chunks)["choices"][0]["message"]
        self.assertEqual([(c["id"], c["function"]["name"], c["function"]["arguments"]) for c in msg["tool_calls"]],
                         [("call_a", "first", a), ("call_b", "second", b)])

    def test_heartbeats_and_the_extras(self):
        chunks = [None, _oai({}, prompt_progress={"phase": "read", "percent": 50}),
                  _oai({"content": "Hello "}), _oai({}, strata_mcp={"server": "s", "tool": "t"}),
                  _oai({"content": "world"}), _oai({}, finish="stop")]
        msg = openai_collect(chunks)["choices"][0]["message"]
        self.assertEqual(msg["content"], "Hello world")   # (None and the heartbeat are not answer content)
        self.assertEqual(msg["strata_mcp"], [{"server": "s", "tool": "t"}])

    def test_late_close_moves_the_text_to_reasoning(self):
        chunks = [_oai({"content": "the thinking "}), _oai({"content": "was here"}),
                  _oai({}, saguaro_late_close=True), _oai({"content": " the answer"}), _oai({}, finish="stop")]
        msg = openai_collect(chunks)["choices"][0]["message"]
        self.assertEqual(msg["reasoning_content"], "the thinking was here")
        self.assertEqual(msg["content"], " the answer")

    def test_logprobs(self):
        lp = [{"token": "a", "logprob": -0.1}, {"token": "b", "logprob": -0.2}]
        chunks = [_oai({"content": "ab"},
                       logprobs={"content": lp, "reasoning_content": [{"token": "r", "logprob": -0.3}]}),
                  _oai({"content": "c"}, logprobs={"content": [{"token": "c", "logprob": -0.4}]}, finish="stop")]
        out = openai_collect(chunks, logprobs=True)
        self.assertEqual(out["choices"][0]["logprobs"]["content"], lp + [{"token": "c", "logprob": -0.4}])
        self.assertEqual(out["choices"][0]["logprobs"]["reasoning_content"], [{"token": "r", "logprob": -0.3}])


def _ant_start(i, block):
    return ("content_block_start", {"type": "content_block_start", "index": i, "content_block": block})


def _ant_delta(i, delta):
    return ("content_block_delta", {"type": "content_block_delta", "index": i, "delta": delta})


def _ant_stop(i):
    return ("content_block_stop", {"type": "content_block_stop", "index": i})


def _ant_message():
    return ("message_start", {"type": "message_start", "message": {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "test-model", "content": [],
        "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 5, "output_tokens": 0}}})


def _ant_end():
    return ("message_delta", {"type": "message_delta",
                              "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                              "usage": {"output_tokens": 4}})


class AnthropicCollectParity(unittest.TestCase):
    """#2542 on our Anthropic collector: the thinking/text/json pieces merge into the same message as the whole
    deltas, and a block the stream never stopped keeps its pieces as before."""

    TEXT = "Paris is 21 degrees. " * 40
    THINKING = "Let me think. " * 30
    ARG = json.dumps({"city": "Paris", "note": "n " * 100})

    def _blocks(self, text_delta, thinking_delta, arg_delta):
        return [_ant_message(),
                _ant_start(0, {"type": "thinking", "thinking": "", "signature": ""}),
                *thinking_delta, _ant_stop(0),
                _ant_start(1, {"type": "text", "text": ""}),
                *text_delta, _ant_stop(1),
                _ant_start(2, {"type": "tool_use", "id": "t1", "name": "get_weather", "input": {}}),
                *arg_delta, _ant_stop(2),
                _ant_end(), ("message_stop", {"type": "message_stop"})]

    def test_pieces_merge_into_the_whole(self):
        streamed = self._blocks(
            [_ant_delta(1, {"type": "text_delta", "text": self.TEXT[i:i + 11]})
             for i in range(0, len(self.TEXT), 11)],
            [_ant_delta(0, {"type": "thinking_delta", "thinking": self.THINKING[i:i + 7]})
             for i in range(0, len(self.THINKING), 7)],
            [_ant_delta(2, {"type": "input_json_delta", "partial_json": self.ARG[i:i + 13]})
             for i in range(0, len(self.ARG), 13)])
        whole = self._blocks(
            [_ant_delta(1, {"type": "text_delta", "text": self.TEXT})],
            [_ant_delta(0, {"type": "thinking_delta", "thinking": self.THINKING})],
            [_ant_delta(2, {"type": "input_json_delta", "partial_json": self.ARG})])
        got = anthropic_collect(streamed)
        self.assertEqual(got, anthropic_collect(whole))
        blocks = got["content"]
        self.assertEqual(blocks[0]["thinking"], self.THINKING)
        self.assertEqual(blocks[1]["text"], self.TEXT)
        self.assertEqual(blocks[2]["input"], json.loads(self.ARG))
        self.assertEqual(got["stop_reason"], "end_turn")

    def test_an_unstopped_block_keeps_its_pieces(self):
        arg = '{"city": "Par'
        events = [_ant_message(),
                  _ant_start(0, {"type": "tool_use", "id": "t1", "name": "get_weather", "input": {}}),
                  _ant_delta(0, {"type": "input_json_delta", "partial_json": arg[:6]}),
                  _ant_delta(0, {"type": "input_json_delta", "partial_json": arg[6:]}),
                  _ant_end()]
        block = anthropic_collect(events)["content"][0]
        self.assertEqual(block["_json"], arg)      # (the stream never stopped the block: its pieces, as before)
        self.assertEqual(block["input"], {})

    def test_empty_pieces_and_none_are_skipped(self):
        events = [None, _ant_message(),
                  _ant_start(0, {"type": "text", "text": ""}),
                  _ant_delta(0, {"type": "text_delta", "text": ""}),
                  _ant_delta(0, {"type": "text_delta", "text": "Hello"}),
                  _ant_delta(0, {"type": "text_delta", "text": ""}),
                  None,
                  _ant_stop(0), _ant_end(), ("message_stop", {"type": "message_stop"})]
        block = anthropic_collect(events)["content"][0]
        self.assertEqual(block["text"], "Hello")


REQ = {"tools": [{"type": "function", "name": "get_weather",
                  "parameters": {"type": "object", "properties": {"city": {"type": "string"}}}}]}


def _run(items):
    def gen():
        yield from items
    return gen()


def _done(tokens=5):
    return ("done", {"finish": "stop", "completion_tokens": tokens})


def shape(response):
    """The response's answer without its random ids: each item as (type, its text or arguments, status)."""
    out = []
    for item in response["output"]:
        text = item["content"][0]["text"] if item["type"] in ("message", "reasoning") else item.get("arguments")
        out.append((item["type"], text, item["status"]))
    return out


class ResponsesParity(unittest.TestCase):
    """#2255 on our Responses generator: the buffered pieces join when the text is read, so the deltas a client
    gets, the snapshot mid-stream, the persisted response and the terminal one all carry the same message."""

    def test_text_pieces_assemble_into_the_final_message(self):
        pieces = ["Hel", "lo ", "the", "re"]
        streamed = list(response_events("test-model", REQ, _run([
            ("event", Event("reasoning", text="Plan. ")),
            *[("event", Event("content", text=p)) for p in pieces],
            _done()])))
        whole = list(response_events("test-model", REQ, _run([
            ("event", Event("reasoning", text="Plan. ")),
            ("event", Event("content", text="".join(pieces))),
            _done()])))
        want = [("reasoning", "Plan. ", "completed"), ("message", "Hello there", "completed")]
        done = [e for e in streamed if e is not None and e[0] == "response.output_text.done"]
        self.assertEqual(done[0][1]["text"], "Hello there")
        self.assertEqual(shape(streamed[-1][1]["response"]), want)
        self.assertEqual(shape(whole[-1][1]["response"]), want)

    def test_a_streamed_call_equals_the_whole_call(self):
        call = ToolCall(name="get_weather", arguments={"city": "Paris"}, id="call_1")
        arg = json.dumps(call.arguments)
        pieces = [arg[i:i + 3] for i in range(0, len(arg), 3)]
        streamed = list(response_events("test-model", REQ, _run([
            ("event", Event("tool_start", call=call)),
            *[("event", Event("tool_args", text=p, call=call)) for p in pieces],
            ("event", Event("tool_call", call=call, complete=True)),
            _done()])))
        whole = list(response_events("test-model", REQ, _run([
            ("event", Event("tool_call", call=call, complete=True)),
            _done()])))
        want = [("function_call", arg, "completed")]
        self.assertEqual(shape(streamed[-1][1]["response"]), want)
        self.assertEqual(shape(whole[-1][1]["response"]), want)
        done = [e for e in streamed if e is not None and e[0] == "response.function_call_arguments.done"]
        self.assertEqual(done[0][1]["arguments"], arg)

    def test_the_wait_snapshot_flushes_the_buffered_pieces(self):
        def gen():
            yield ("event", Event("content", text="Hel"))
            time.sleep(0.02)
            yield ("ping", None)
            yield ("event", Event("content", text="lo"))
            yield _done(2)

        with patch.dict(os.environ, {"SAGUARO_WAIT_EVENT_S": "0.01"}):
            events = list(response_events("test-model", REQ, gen()))
        waits = [e for e in events if e is not None and e[0] == "response.in_progress"]
        self.assertEqual(waits[0][1]["response"]["output"], [])            # (the stream's opening)
        self.assertEqual(waits[1][1]["response"]["output"][0]["content"][0]["text"], "Hel")
        self.assertEqual(events[-1][1]["response"]["output"][0]["content"][0]["text"], "Hello")

    def test_persist_receives_the_joined_response(self):
        persisted = []
        events = list(response_events("test-model", REQ, _run([
            ("event", Event("content", text="Hel")), ("event", Event("content", text="lo")), _done(2)]),
            persist=persisted.append))
        self.assertEqual(len(persisted), 1)
        self.assertEqual(shape(persisted[0]), [("message", "Hello", "completed")])
        self.assertEqual(shape(persisted[0]), shape(events[-1][1]["response"]))

    def test_arguments_that_disagree_fail_the_response(self):
        call = ToolCall(name="get_weather", arguments={"city": "Paris"}, id="call_1")
        events = list(response_events("test-model", REQ, _run([
            ("event", Event("tool_start", call=call)),
            ("event", Event("tool_args", text='{"city": "Par', call=call)),
            ("event", Event("tool_args", text='is"}', call=call)),
            ("event", Event("tool_call", call=ToolCall(name="get_weather", arguments={"city": "Rome"},
                                                       id="call_1"), complete=True)),
            _done()])))
        self.assertEqual(events[-1][0], "response.failed")
        self.assertIn("streamed function arguments differ from the completed call",
                      events[-1][1]["response"]["error"]["message"])


if __name__ == "__main__":
    unittest.main()