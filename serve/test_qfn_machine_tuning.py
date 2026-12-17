"""PLAN-p11-calib-profile step 3's tests for the engine's load side (serve/qfn_engine.py's engine_args ->
machine_tuning_args -> tools/machine_profile.py), CPU-only and without a GPU or an engine binary: the
profile reaches the engine's args at load, the config's own args and the environment's keys win over
it, a stale build stamp is ignored with one log line, and ignore_machine_profile / --repeatable turn
the whole thing off.  The profile files live under scratch/ (the house rule: no system temp); the
device key, the profile folder and the stamp probe are patched module attributes of tools.machine_profile.

    python -m unittest serve.test_qfn_machine_tuning
"""
from __future__ import annotations

import contextlib
import io
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from serve.qfn_engine import engine_args, machine_tuning_args  # noqa: E402
import machine_profile as MP  # noqa: E402

DEVICE = {"key": "nv:test", "name": "fake", "driver_major": None, "host_cpu": "fake"}
STAMP = "stamp-cur"


def _scratch_root(test):
    """Temp files stay under the worktree's git-ignored scratch/ (the house rule), never the system temp."""
    d = ROOT / "scratch" / "p11-test-qfn-machine-tuning" / test
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    return d


def _profile(directory, values, quant="m", stamp=STAMP):
    """A profile file the way the calibration writes it (the layer's own render), for `directory`'s
    patched device key."""
    rows, _ = MP.rows_for_qfn({"model_name": quant}, {"settings": values, "report": {"tok_s": 78.0}},
                              build_stamp=stamp)
    p = MP.profile_path(directory, DEVICE["key"])
    p.write_text(MP.render(DEVICE, dict(MP.made_by(build_stamp=stamp), date="2026-12-17"), rows),
                 encoding="utf-8")
    return p


class MachineTuningAtLoad(unittest.TestCase):
    def setUp(self):
        self.d = _scratch_root(self.id().rsplit(".", 1)[-1])
        self.cfg = {"args": ["--pack", "p"], "model_name": "m"}
        for patcher in (mock.patch.object(MP, "PROFILE_DIR", self.d),
                        mock.patch.object(MP, "device_key", lambda **kw: DEVICE["key"]),
                        mock.patch.object(MP, "stamp_of", lambda exe=None: STAMP)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def engine_args(self, cfg=None, args=None):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            out = engine_args({**(cfg or self.cfg), "args": list(args if args is not None else self.cfg["args"])})
        return out, buf.getvalue()

    def test_no_profile_file_leaves_the_args_and_the_log_alone(self):
        out, said = self.engine_args()
        self.assertEqual(out, ["--pack", "p", "--batch", "1"])
        self.assertEqual(said, "")

    def test_the_profile_values_reach_the_engine_args_with_their_source(self):
        _profile(self.d, {"--pcie-frac": "0.20", "--spec-min-p": "0.70", "--pool-workers": "3",
                          "--prefill-pipe": "1536"})
        out, said = self.engine_args()
        self.assertEqual(out, ["--pack", "p", "--batch", "1", "--pcie-frac", "0.2", "--spec-min-p", "0.7",
                               "--pool-workers", "3", "--prefill-pipe", "1536"])
        self.assertIn("[saguaro] tuning: pcie_frac=0.2 (compiled the engine's own; profile 2026-12-17)", said)
        self.assertIn("[saguaro] tuning: spec_min_p=0.7 (compiled 0.5; profile 2026-12-17)", said)
        self.assertIn("[saguaro] tuning: cpu_workers=3 (compiled the engine's own; profile 2026-12-17)", said)
        self.assertIn("[saguaro] tuning: prefill_pipe=1536 (compiled the engine's own; profile 2026-12-17)", said)

    def test_a_value_the_config_names_is_left_to_the_config(self):
        _profile(self.d, {"--pcie-frac": "0.20", "--spec-min-p": "0.70"})
        out, said = self.engine_args(args=["--pack", "p", "--pcie-frac", "0.35"])
        self.assertEqual(out, ["--pack", "p", "--pcie-frac", "0.35", "--batch", "1", "--spec-min-p", "0.7"])
        self.assertIn("pcie_frac=0.35 (config; profile 2026-12-17 not applied)", said)
        self.assertIn("spec_min_p=0.7 (compiled 0.5; profile 2026-12-17", said)

    def test_a_value_the_environment_names_is_left_to_the_environment(self):
        _profile(self.d, {"--prefill-pipe": "1536"})
        cfg = {**self.cfg, "env": {"SAGUARO_PREFILL_PIPE": "500"}}
        out, said = self.engine_args(cfg=cfg)
        self.assertEqual(out, ["--pack", "p", "--batch", "1"])
        self.assertIn("prefill_pipe=500 (env; profile 2026-12-17 not applied)", said)

    def test_a_stale_build_stamp_is_ignored_with_one_log_line(self):
        _profile(self.d, {"--pcie-frac": "0.20"}, stamp="stamp-old")
        out, said = self.engine_args()
        self.assertEqual(out, ["--pack", "p", "--batch", "1"])
        lines = [x for x in said.splitlines() if x.strip()]
        self.assertEqual(len(lines), 1)
        self.assertIn("build stamp", lines[0])
        self.assertIn("stamp-old", lines[0])

    def test_the_ignore_switch_runs_the_compiled_defaults(self):
        _profile(self.d, {"--pcie-frac": "0.20"})
        for cfg in ({**self.cfg, "ignore_machine_profile": True},
                    {**self.cfg, "settings": {"ignore_machine_profile": True}}):
            out, said = self.engine_args(cfg=cfg)
            self.assertEqual(out, ["--pack", "p", "--batch", "1"])
            self.assertIn("ignore_machine_profile", said)

    def test_repeatable_mode_is_left_alone(self):
        _profile(self.d, {"--pcie-frac": "0.20"})
        out, said = self.engine_args(cfg={**self.cfg, "repeatable": True})
        self.assertIn("--repeatable", out)
        self.assertNotIn("--pcie-frac", out)
        self.assertNotIn("[saguaro] tuning", said)

    def test_another_quant_s_row_is_not_this_config_s(self):
        _profile(self.d, {"--pcie-frac": "0.20"}, quant="UD-Q4_K_XL")
        out, said = self.engine_args()
        self.assertEqual(out, ["--pack", "p", "--batch", "1"])
        self.assertEqual(said, "")

    def test_machine_tuning_args_is_the_load_s_entry_point(self):
        _profile(self.d, {"--pcie-frac": "0.20"})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            out = machine_tuning_args(self.cfg, ["--pack", "p"])
        self.assertEqual(out[-2:], ["--pcie-frac", "0.2"])
        self.assertIn("[saguaro] tuning: pcie_frac=0.2", buf.getvalue())


if __name__ == "__main__":
    unittest.main()