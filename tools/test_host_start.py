"""./saguaro.sh starts what the setup writes for a model on the model host (Muse Glimmer, NemoChonk): 1.4.1 looked for
the pack in the old engines' "args" and stopped with "the pack is missing (None)".  No GPU needed."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import saguaro as maya
from tools.glimmer import setup as GL


def setup_args(**kw):
    base = dict(model=None, nc_geometry=None, mm3_quant=None, model_dir=None, models_dir=None, backend="cuda", yes=True,
                port=None, host=None, api_key=None, env=[], parallel=None, context=None, download_model=False,
                no_vision=False, gpus=None, gpu=None, llama_dir=None)
    base.update(kw)
    return SimpleNamespace(**base)


class HostStartTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.exe = self.root / "saguaro-model"
        self.exe.touch()
        self.said, self.failed = [], []

        def fail(why, *rest):
            self.failed.append(why)
            raise SystemExit(1)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name, kw in (("ROOT", {"new": self.root}), ("MODEL_HOST_EXE", {"new": self.exe}), ("ok", {}),
                         ("refresh_engine", {"return_value": None}), ("select_build_backend", {}),
                         ("write_run_script", {"side_effect": lambda p, port: p.with_name("run.sh")}),
                         ("say", {"side_effect": lambda m="": self.said.append(m)}), ("fail", {"side_effect": fail})):
            p = patch.object(maya, name, **kw)
            p.start()
            self.addCleanup(p.stop)

    def written(self, which, backend="cuda"):
        """The config the setup writes, its files on disk."""
        d = self.root / which
        d.mkdir()
        shards = [d / f"m-{i:05d}-of-00002.gguf" for i in (1, 2)]
        for f in (*shards, d / "draft.gguf"):
            f.touch()
        pc = {"backend": backend, "gpus": [{"index": 0, "vram_gb": 16.0}, {"index": 1, "vram_gb": 16.0}]}
        a = setup_args(backend=backend)
        if which == "glimmer":
            files = {"model": shards[0], "drafter": d / "draft.gguf"}
            return maya.write_config_glimmer(a, pc, {"lib_dirs": []}, d, GL.default_pack_name(), files, 262144, 2,
                                             self.root, {})
        files = {"model": shards[0], "model_files": shards, "mmproj": d / "mm.gguf", "mtp": d / "draft.gguf"}
        return maya.write_config_nemochonk(a, pc, {"lib_dirs": []}, d, "nano", "mxfp4", files, 262144, 2, self.root, {})

    def start(self, path, **kw):
        return maya.server_command(path, setup_args(**kw))

    def test_the_setups_config_starts(self):
        for which in ("glimmer", "nemochonk"):
            with self.subTest(model=which):
                path = self.written(which)
                cmd, _, info = self.start(path)
                self.assertEqual(self.failed, [])
                self.assertEqual(cmd[cmd.index("--config") + 1], str(path))
                self.assertEqual(info["context"], 262144)
                self.assertFalse([m for m in self.said if "expert tier" in m], "GLM's loading text")

    def test_a_missing_file_is_named(self):
        for n, which in enumerate(("glimmer", "nemochonk")):
            path = self.written(which)
            for name in ("m-00001-of-00002.gguf", "m-00002-of-00002.gguf", "draft.gguf"):
                with self.subTest(model=which, file=name):
                    f = self.root / which / name
                    f.unlink()
                    self.failed.clear()
                    with self.assertRaises(SystemExit):
                        self.start(path)
                    self.assertIn(name, self.failed[0])
                    f.touch()

    def test_parallel_is_kept_as_the_hosts_key(self):
        for which in ("glimmer", "nemochonk"):
            with self.subTest(model=which):
                path = self.written(which)
                self.start(path, parallel=3)
                cfg = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(cfg["parallel"], 3)
                self.assertNotIn("args", cfg)


if __name__ == "__main__":
    unittest.main()
