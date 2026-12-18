"""serve/test_delete_qe_refusals.py - p3-delete-qe-refusals (1.4 P3 item 13, server):
the pin that NO memory refusal exists on the server side (ref/SPEC-saguaro.md section 7's Removed list:
EngineOutOfVram, EngineOutOfRam and "the GPU had no free memory ... try it again" are gone; ERR-8's gpu_busy is
gone - such a request WAITS with heartbeats, MEM-9 / D-038; CTX-1 / D-001: a request whose prompt + answer fits
max_context is answered, never refused or truncated for memory).

What these pin, per the plan's item 1:
  * no code path in serve/ maps an engine line to a memory refusal: no Name/Attribute reference to
    EngineOutOfVram / EngineOutOfRam / GpuBusy / RAM_SHORT / VRAM_SHORT in any hand-written serve/*.py (the AST
    scan is over the code, so a docstring recording the history is not an offender), the driver's raise_bad_finish
    and engine_refusal carry no memory branch, and server.py's old _memory_refusal guard is gone;
  * a request that waits for memory is ANSWERED on the saguaro-fake engine: the stand-in refuses one admission
    (BADM 0 solo - the marker the driver waits on), the driver waits for room with heartbeats, tries a slot again,
    and the answer completes with the fake model's own tokens;
  * the wait replacements are in place: the engine's BWAIT / BPAUSE lines are heartbeats wherever slot lines are
    read (the interim line protocol, ARCH 1.2), and the driver's BGEN-refusal path waits and retries instead of
    raising (no `raise GpuBusy` anywhere).

    python -m unittest serve.test_delete_qe_refusals -v
"""
import ast
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path[:0] = [str(ROOT)]

from serve import qfn_engine as QE
import models.fake as MF

SCRIPT = ROOT / "models" / "fake" / "saguaro_fake.py"
MEMORY_NAMES = ("EngineOutOfVram", "EngineOutOfRam", "GpuBusy", "RAM_SHORT", "VRAM_SHORT")


def _serve_sources():
    """Every hand-written serve/*.py (tests included here: the pin is over the whole of serve/, and a test that
    rebuilt a memory refusal would be a code path too) as (rel path, source)."""
    out = []
    for p in sorted((ROOT / "serve").glob("*.py")):
        out.append((p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8", errors="replace")))
    return out


def _memory_refs(text):
    """(line, name) of every CODE reference to a memory-refusal name: a Name or Attribute node, or a class /
    function definition by that name.  Strings and docstrings are prose (the history stays recordable); the scan
    reads the syntax, so a mapping cannot hide in one."""
    found = []
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in MEMORY_NAMES:
            found.append((node.lineno, node.id))
        elif isinstance(node, ast.Attribute) and node.attr in MEMORY_NAMES:
            found.append((node.lineno, node.attr))
        elif isinstance(node, ast.ClassDef) and node.name in MEMORY_NAMES:
            found.append((node.lineno, node.name))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in MEMORY_NAMES:
            found.append((node.lineno, node.name))
    return found


def _function_of(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def _string_constants(fn):
    return [n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


class NoMemoryRefusalInServe(unittest.TestCase):
    """The source pins: the classes are gone, no branch re-casts an engine line as a memory refusal, and the
    server's response code names none of them (tools/lint/err_lint.py pins the same for the response side)."""

    # @rule CTX-1
    def test_no_code_path_in_serve_maps_an_engine_line_to_a_memory_refusal(self):
        offenders = []
        for rel, text in _serve_sources():
            try:
                offenders += [(rel, no, name) for no, name in _memory_refs(text)]
            except SyntaxError:
                offenders.append((rel, 0, "<unparseable>"))
        self.assertEqual(offenders, [], "a memory-refusal name in serve/'s code - the ERR set's Removed list "
                                        "forbids it (CTX-1 / D-038): a request that waits for memory is answered, "
                                        "never refused")

    def test_the_driver_defines_none_of_them(self):
        text = (ROOT / "serve" / "qfn_engine.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        defined = {n.name for n in ast.walk(tree)
                   if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in MEMORY_NAMES}
        self.assertEqual(defined, set())

    def test_raise_bad_finish_keeps_only_the_non_finite(self):
        tree = ast.parse((ROOT / "serve" / "qfn_engine.py").read_text(encoding="utf-8"))
        fn = _function_of(tree, "raise_bad_finish")
        self.assertIsNotNone(fn)
        words = {s for s in _string_constants(fn) if s in ("vram", "ram", "nonfinite")}
        self.assertEqual(words, {"nonfinite"}, "#879 stays; the memory ends are gone (the Removed list)")

    def test_engine_refusal_has_no_memory_branch(self):
        tree = ast.parse((ROOT / "serve" / "qfn_engine.py").read_text(encoding="utf-8"))
        fn = _function_of(tree, "engine_refusal")
        self.assertIsNotNone(fn)
        memory = [s for s in _string_constants(fn)
                  if s.startswith("no RAM") or s.startswith("no VRAM")]
        self.assertEqual(memory, [], "the ERR / BRE text is the request's ValueError like any other engine word")

    def test_the_server_has_no_memory_refusal_guard(self):
        text = (ROOT / "serve" / "server.py").read_text(encoding="utf-8")
        names = {n.id for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Name)}
        attrs = {n.attr for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Attribute)}
        self.assertNotIn("_memory_refusal", names | attrs)
        self.assertNotIn("_MEMORY_REFUSAL", names)
        self.assertNotIn("GpuBusy", attrs)               # (the except lists dropped it: ERR-8)

    def test_the_driver_never_raises_gpubusy_and_waits_instead(self):
        text = (ROOT / "serve" / "qfn_engine.py").read_text(encoding="utf-8")
        self.assertNotIn("raise GpuBusy", text)
        self.assertIn("gpu_busy is gone", text)           # (the BGEN-refusal path's wait says why: ERR-8 / D-038)

    def test_the_wait_lines_are_heartbeats_wherever_slot_lines_are_read(self):
        # (the replacements the plan names: the engine WAITS / PAUSES for memory and says so with BWAIT / BPAUSE -
        #  ARCH 1.2's interim line protocol, handled as heartbeats; the driver never turns them into an end)
        text = (ROOT / "serve" / "qfn_engine.py").read_text(encoding="utf-8")
        self.assertIn('PAUSE_LINES = ("BPAUSE ", "BRESUME ", "BWAIT ")', text)
        self.assertGreaterEqual(text.count("line.startswith(PAUSE_LINES)"), 4)


class TheWaitingRequestIsAnswered(unittest.TestCase):
    """The behaviour pin on the saguaro-fake engine: a request the card refuses one admission for WAITS (heartbeats
    out) and is ANSWERED - the plan's "a request that waits for memory is answered on the saguaro-fake engine"."""

    # @rule CTX-1
    def test_a_request_that_waits_for_memory_is_answered_on_the_saguaro_fake(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "requests.log"
            os.environ["SAGUARO_FAKE_ADMIT_FAIL"] = "1"     # the stand-in refuses the FIRST admission (BADM 0 solo)
            os.environ["SAGUARO_FAKE_ADMIT_WHY"] = "solo"
            real = QE.subprocess.Popen
            try:
                with mock.patch.object(QE.subprocess, "Popen",
                                       lambda cmd, **kw: real([sys.executable, str(SCRIPT), *cmd[1:]], **kw)):
                    eng = QE.StrataEngine("saguaro-fake", ["--batch", "2", "--log", str(log)])
                try:
                    ids = [7, 8, 9]
                    out = [t for t in eng.generate_batched(list(ids), 4, {}, threading.Event()) if t is not None]
                finally:
                    eng.unload()
            finally:
                os.environ.pop("SAGUARO_FAKE_ADMIT_FAIL", None)
                os.environ.pop("SAGUARO_FAKE_ADMIT_WHY", None)
            self.assertEqual(out, MF.answer_tokens(ids, 4), "answered after the wait, not failed by it")


if __name__ == "__main__":
    unittest.main()