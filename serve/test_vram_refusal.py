"""p3-delete-qe-refusals (1.4 P3 item 13; ref/SPEC-saguaro.md section 7's Removed list, CTX-1 / D-038 / D-001):
the engine's context-grow and level-switch ERR text ("no RAM is left", "no VRAM is left", "no VRAM for the YaRN
RoPE rows") is no longer re-cast into a memory-refusal class - EngineOutOfVram / EngineOutOfRam are gone, the
engine WAITS and PAUSES for memory (BWAIT / BPAUSE heartbeats) and never ends a request for it, so the text
reaches the request as the engine's own ValueError, word for word."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from serve.qfn_engine import EngineNonFinite, engine_refusal


class RefusalWording(unittest.TestCase):
    def test_vram_text_is_the_engine_s_own_words(self):
        e = engine_refusal("no VRAM is left for this request's context (546145 tokens): the card's expert cache "
                           "gave all it can")
        self.assertIsInstance(e, ValueError)
        self.assertNotIsInstance(e, EngineNonFinite)     # (never the #879 retry-once path any more)
        self.assertIn("no VRAM is left", str(e))

    def test_yarn_rows_text_is_the_engine_s_own_words_too(self):
        # (P124e round 7's YaRN switch ERR: the same card, the same word-for-word rule)
        for msg in ("no VRAM for the YaRN RoPE rows", "no VRAM for its YaRN RoPE rows"):
            e = engine_refusal(msg)
            self.assertIsInstance(e, ValueError)
            self.assertNotIsInstance(e, EngineNonFinite)
            self.assertIn("YaRN RoPE rows", str(e))

    def test_ram_text_is_the_engine_s_own_words_too(self):
        e = engine_refusal("no RAM is left to pin 300000 cells of context in slot 2")
        self.assertIsInstance(e, ValueError)
        self.assertIn("300000 cells", str(e))

    def test_ordinary_refusal_stays_the_requests(self):
        e = engine_refusal("a token id is outside the vocabulary")
        self.assertNotIsInstance(e, EngineNonFinite)

    def test_the_classes_are_gone_from_the_driver(self):
        tree = ast.parse((ROOT / "serve" / "qfn_engine.py").read_text(encoding="utf-8"))
        defined = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
        self.assertNotIn("EngineOutOfVram", defined)
        self.assertNotIn("EngineOutOfRam", defined)
        self.assertNotIn("GpuBusy", defined)             # (ERR-8: gpu_busy is gone - such a request waits)


if __name__ == "__main__":
    unittest.main()