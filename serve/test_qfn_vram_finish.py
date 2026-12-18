"""p3-delete-qe-refusals (1.4 P3 item 13, the ERR set's Removed list, CTX-1 / D-001): a DONE / BDONE that says
`vram` or `ram` is no longer a request's failure - the engine WAITS and PAUSES for memory (BWAIT / BPAUSE, the
interim line protocol's heartbeats) and never ends a request for it, so the driver's raise_bad_finish keeps only
#879's non-finite, and the engine's ERR / BRE text is the request's ValueError like any other engine word -
EngineOutOfVram / EngineOutOfRam are gone.  And the engine's stdout ERR lines still reach its log."""
import queue
import tempfile
import threading
import unittest
from pathlib import Path

from serve.qfn_engine import EngineNonFinite, StrataEngine, engine_refusal, raise_bad_finish


class BadFinish(unittest.TestCase):
    def test_vram_and_ram_finishes_raise_nothing(self):
        # (the old mapping is gone: a stray `vram` / `ram` end is not a memory refusal - the request ends with
        #  what it made; the engine waits for memory instead, BWAIT / BPAUSE)
        raise_bad_finish("vram")
        raise_bad_finish("ram")

    def test_nonfinite_unchanged(self):
        with self.assertRaises(EngineNonFinite):
            raise_bad_finish("nonfinite")

    def test_memory_words_in_err_text_are_the_engine_s_own_words(self):
        # (CTX-1 / D-038: no class re-casts the text; the ValueError carries the engine's line as it is)
        e = engine_refusal("no RAM is left to pin 300000 cells of context in slot 2")
        self.assertIsInstance(e, ValueError)
        self.assertNotIsInstance(e, EngineNonFinite)
        self.assertIn("300000 cells", str(e))
        e = engine_refusal("no VRAM is left for this request's context (546145 tokens): the card's expert cache "
                           "gave all it can")
        self.assertIsInstance(e, ValueError)
        self.assertIn("no VRAM is left", str(e))

    def test_ordinary_finishes_pass(self):
        for f in ("stop", "length", "cancel", None):
            raise_bad_finish(f)


class ErrLinesLogged(unittest.TestCase):
    def test_err_line_goes_to_the_log(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "engine.log"
            eng = StrataEngine.__new__(StrataEngine)

            class Proc:
                stdout = iter(["T 5\n", "ERR verify: batch instantiate: out of memory (CUDA3, 2 MiB free)\n"])

            eng.proc, eng.lines, eng.slot_q = Proc(), queue.Queue(), []
            eng.log = open(p, "a", encoding="utf-8")
            t = threading.Thread(target=eng._pump)
            t.start()
            t.join(5)
            eng.log.close()
            text = p.read_text()
            self.assertIn("[saguaro] engine said: ERR verify: batch instantiate: out of memory (CUDA3, 2 MiB free)", text)
            self.assertNotIn("T 5", text)
            self.assertEqual(eng.last_err, "verify: batch instantiate: out of memory (CUDA3, 2 MiB free)")


if __name__ == "__main__":
    unittest.main()
