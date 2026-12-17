"""tools/test_check_stock_configure.py - the option list tools/check_stock_configure.py configures with IS the
setup's: each variant's line is compared against saguaro.py's own builder (compile_engine / compile_engine_hip)
called here with the same inputs under this test's own monkeypatched cmake_steps - the plan's drift guard: a
list kept by hand in the check would not follow a builder that grew an option, and the 1.4.0-beta.2 break was
exactly a configure-shape bug the one-engine builds never saw.  The shape pins name the stock setup's shared
folder: every engine in one configure (-DSAGUARO_QFN=ON on the top project's options), the tree's build/ as
the captured -B (the check repoints it), Ninja everywhere.  No GPU, no cmake run, no engine: the builders stop
at the captured configure line (nothing past it - stamp, build/, compile - runs).

    python -m unittest tools.test_check_stock_configure
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
os.environ.setdefault("TMPDIR", str(REPO / "scratch" / "tmp"))   # (temp files stay inside the tree)
Path(os.environ["TMPDIR"]).mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_stock_configure as CSC  # noqa: E402


class Stop(Exception):
    """This test's own builder stop: the patched cmake_steps raises it, the test catches it."""


class StockOptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = CSC.load_saguaro(REPO)
        if cls.mod.pick_cmake() is None or not (cls.mod.venv_tool("ninja") or shutil.which("ninja")):
            raise unittest.SkipTest("no cmake >= 3.24 or no ninja on this box - the builders stop before "
                                    "their configure line")

    def capture_direct(self, kind, archs=None, nvcc=None, pc=None, llama=None):
        """The builder's own configure line, captured by this test's own monkeypatch - independent of the
        check's capture, so the two lists are compared across two patchings of the same builder."""
        got = []

        def cap(conf, build, env, *a, **k):
            got.append(list(conf))
            raise Stop()

        orig = self.mod.cmake_steps
        self.mod.cmake_steps = cap
        try:
            if kind == "cuda":
                self.mod.compile_engine(archs, [0], nvcc, None, llama, CSC.SRC, target=self.mod.QFN_TARGET)
            else:
                self.mod.compile_engine_hip(pc, llama, CSC.SRC, target=self.mod.QFN_TARGET)
        except Stop:
            pass
        finally:
            self.mod.cmake_steps = orig
        self.assertEqual(len(got), 1, f"the {kind} builder reached its build step more than once")
        return got[0]

    @staticmethod
    def opt(conf, name):
        """The value of one option of a captured line: -DNAME VALUE / -DNAME=VALUE / NAME VALUE."""
        for i, tok in enumerate(conf):
            if tok == name and i + 1 < len(conf):
                return conf[i + 1]
            if tok.startswith(name + "="):
                return tok.split("=", 1)[1]
        return None

    def test_cuda_options_are_the_builders_own(self):
        arch = CSC.CUDA_ARCHS[0]
        nvcc = next((c for c in self.mod.nvcc_candidates() if c and Path(c).exists()), "/usr/bin/nvcc")
        llama = REPO / "third_party" / "llama.cpp"   # (the capture never reads it: the builder names it)
        direct = self.capture_direct("cuda", archs=[arch], nvcc=nvcc, llama=llama)
        conf, _env = CSC.stock_options(self.mod, "cuda", archs=[arch], nvcc=nvcc, llama=llama)
        self.assertEqual(conf, direct,
                         "the check's CUDA options are not the builder's - a hand-kept list has drifted")
        # the stock setup's shared folder: every engine in one configure, on the tree's own build/
        self.assertEqual(self.opt(conf, "-DSAGUARO_QFN"), "ON")
        self.assertEqual(self.opt(conf, "-DMAYA_ENABLE_CUDA"), "ON")
        self.assertEqual(self.opt(conf, "-DCMAKE_BUILD_TYPE"), "Release")
        self.assertEqual(self.opt(conf, "-DCMAKE_CUDA_ARCHITECTURES"), str(arch))
        self.assertEqual(self.opt(conf, "-DMAYA_GGML_DIR"), str(llama))
        self.assertEqual(self.opt(conf, "-DSAGUARO_QFN_GGML_DIR"), str(llama))
        self.assertEqual(self.opt(conf, "-B"), str(self.mod.BUILD))
        self.assertEqual(self.opt(conf, "-G"), "Ninja")
        # the builder's cmake is the line's first word (the check runs it as captured)
        self.assertTrue(Path(conf[0]).exists(), f"the builder's cmake {conf[0]} is not on this box")

    def test_hip_options_are_the_builders_own(self):
        pc = {"backend": "hip", "gpus": [{"index": 0, "arch": self.mod.HIP_ARCHS[0]}],
              "archs": list(self.mod.HIP_ARCHS), "rocm": "/nonexistent/rocm"}
        llama = REPO / "third_party" / "llama.cpp"
        direct = self.capture_direct("hip", pc=pc, llama=llama)
        conf, _env = CSC.stock_options(self.mod, "hip", pc=pc, llama=llama)
        self.assertEqual(conf, direct,
                         "the check's HIP options are not the builder's - a hand-kept list has drifted")
        self.assertEqual(self.opt(conf, "-DSAGUARO_QFN"), "ON")
        self.assertEqual(self.opt(conf, "-DMAYA_ENABLE_HIP"), "ON")
        self.assertEqual(self.opt(conf, "-DMAYA_ENABLE_CUDA"), "OFF")
        self.assertEqual(self.opt(conf, "-DCMAKE_BUILD_TYPE"), "Release")
        self.assertEqual(self.opt(conf, "-DCMAKE_HIP_ARCHITECTURES"), ";".join(self.mod.HIP_ARCHS))
        self.assertEqual(self.opt(conf, "-DMAYA_GGML_DIR"), str(llama))
        self.assertEqual(self.opt(conf, "-DSAGUARO_QFN_GGML_DIR"), str(llama))
        self.assertEqual(self.opt(conf, "-B"), str(self.mod.BUILD))
        self.assertEqual(self.opt(conf, "-G"), "Ninja")

    def test_repoint_build_dir_moves_only_the_b(self):
        conf = ["/usr/bin/cmake", "-G", "Ninja", "-S", str(REPO), "-B", str(self.mod.BUILD),
                "-DCMAKE_BUILD_TYPE=Release", "-DSAGUARO_QFN=ON"]
        new = Path(REPO / "scratch" / "check-stock-configure" / "x" / "build")
        out = CSC.repoint_build_dir(conf, new)
        self.assertEqual(self.opt(out, "-B"), str(new))
        self.assertEqual(self.opt(out, "-S"), str(REPO))
        self.assertEqual(self.opt(out, "-DSAGUARO_QFN"), "ON")
        self.assertEqual(len(out), len(conf))
        self.assertEqual(conf[6], str(self.mod.BUILD), "the captured line itself must not be edited")

    def test_llama_dir_rule(self):
        env_backup = os.environ.pop("SAGUARO_LLAMA_DIR", None)
        try:
            with tempfile.TemporaryDirectory() as t:
                t = Path(t)
                full = t / "llama.cpp"
                (full / "ggml").mkdir(parents=True)
                (full / "gguf-py").mkdir()
                (full / "ggml" / "CMakeLists.txt").write_text("")
                self.assertEqual(CSC.llama_dir(t, str(full)), full.resolve())
                self.assertEqual(CSC.llama_dir(t, None), None)   # (the synthetic repo has no third_party/llama.cpp)
                partial = t / "partial"
                (partial / "ggml").mkdir(parents=True)
                self.assertIsNone(CSC.llama_dir(t, str(partial)),
                                  "a folder without ggml/CMakeLists.txt + gguf-py/ is not a checkout")
        finally:
            if env_backup is not None:
                os.environ["SAGUARO_LLAMA_DIR"] = env_backup


if __name__ == "__main__":
    unittest.main()