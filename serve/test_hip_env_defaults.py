"""AMD: the engine starts with the runtime's per-command timing on (ROCm's signal lists grow for good without it)."""
import os
import unittest
from unittest import mock

from serve import qfn_engine as QE

KEY = "GPU_FORCE_QUEUE_PROFILING"


class HipEnvDefaults(unittest.TestCase):
    def env_of(self, cfg, shell=None):
        base = {k: v for k, v in os.environ.items() if k != KEY}
        base.update(shell or {})
        with mock.patch.dict(os.environ, base, clear=True), \
             mock.patch.object(QE, "hip_auto_devices", return_value=None):
            return QE.child_env(cfg)

    @unittest.skipIf(os.name == "nt", "Linux's runtime")
    def test_amd_gets_it(self):
        self.assertEqual(self.env_of({"backend": "hip"}).get(KEY), "1")

    def test_a_set_value_stays(self):
        self.assertEqual(self.env_of({"backend": "hip", "env": {KEY: "0"}}).get(KEY), "0")
        self.assertEqual(self.env_of({"backend": "hip"}, {KEY: "0"}).get(KEY), "0")

    def test_other_cards_do_not(self):
        self.assertNotIn(KEY, self.env_of({"backend": "cuda"}))
        self.assertNotIn(KEY, self.env_of({}))

    def test_windows_does_not(self):
        with mock.patch.object(QE.os, "name", "nt"):
            self.assertNotIn(KEY, QE.hip_env_defaults({}))


if __name__ == "__main__":
    unittest.main()
