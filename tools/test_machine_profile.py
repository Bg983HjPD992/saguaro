"""PLAN-p11-calib-profile step 3's tests for tools/machine_profile.py, CPU-only and without a GPU: the
schema round-trip, the stale-build-stamp ignore, the precedence (compiled < profile < env) and the
writer's rules - on recorded inputs and fake sysfs/stamp files under scratch/ (the house rule: no
system temp).

    python -m unittest tools.test_machine_profile
"""
from __future__ import annotations

import io
import json
import shutil
import sys
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import machine_profile as MP  # noqa: E402

DEVICE = {"key": "nv:1eb8", "name": "Tesla T4", "driver_major": 580, "host_cpu": "E5-2660 v2"}
MADE = {"tool": "saguaro calibrate 1.3.10", "date": "2026-12-17", "build_stamp": "stamp-a"}


def _scratch_root():
    """Temp files stay under the worktree's git-ignored scratch/ (the house rule), never the system temp."""
    scratch = ROOT / "scratch" / "p11-test-machine-profile"
    scratch.mkdir(parents=True, exist_ok=True)
    return scratch


def _result(settings=None, tok_s=78.9, confirm=None, default=None):
    rep: dict = {"tok_s": tok_s}
    if default is not None:
        rep["default"] = default
    if confirm is not None:
        rep["confirm"] = confirm
    return {"settings": settings or {}, "report": rep}


CONFIRMED = {"0.2/0.7": [80.0, 81.0], "0.55/0.5": [74.0, 75.0]}
DEFAULTS = {"pcie_frac": 0.55, "spec_min_p": 0.5}
WINNERS = {"--pcie-frac": "0.20", "--spec-min-p": "0.70"}


class SchemaRoundTrip(unittest.TestCase):
    def test_render_round_trips_through_tomllib(self):
        rows, notes = MP.rows_for_qfn({"model_name": "m"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                      build_stamp="stamp-a")
        self.assertEqual(notes, [])
        text = MP.render(DEVICE, MADE, rows)
        data = tomllib.loads(text)
        self.assertEqual(data["schema"], 1)
        self.assertEqual(data["device"]["key"], "nv:1eb8")
        self.assertEqual(data["made_by"]["build_stamp"], "stamp-a")
        row = data["row"][0]
        self.assertEqual((row["family"], row["quant"]), ("qfn", "m"))
        self.assertEqual(row["values"], {"pcie_frac": 0.2, "spec_min_p": 0.7})
        self.assertEqual(row["evidence"]["solo"], 78.9)
        self.assertAlmostEqual(row["evidence"]["gain"], 0.0805)
        self.assertEqual(row["evidence"]["build_stamp"], "stamp-a")

    def test_render_is_deterministic_and_rows_sort(self):
        rows = [{"family": "qfn", "quant": "b", "values": {"pcie_frac": 0.2}, "evidence": {}},
                {"family": "qfn", "quant": "a", "values": {"pcie_frac": 0.35}, "evidence": {}}]
        first = MP.render(DEVICE, MADE, rows)
        self.assertEqual(first, MP.render(DEVICE, MADE, list(reversed(rows))))
        self.assertLess(first.index('quant = "a"'), first.index('quant = "b"'))

    def test_write_then_load_round_trips(self):
        d = _scratch_root() / "round-trip"
        rows, _ = MP.rows_for_qfn({"model_name": "m"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                  build_stamp="stamp-a")
        path = MP.write_profile(d, DEVICE, MADE, rows, say=lambda *_: None)
        self.assertEqual(path.name, "nv_1eb8.toml")          # the key's colons stay out of the file name
        self.assertTrue(path.is_file())
        data = MP.load_profile(path)
        self.assertIsNotNone(data)
        self.assertEqual(data["device"]["key"], "nv:1eb8")    # ... and stay in the file
        self.assertEqual(data["row"][0]["values"]["pcie_frac"], 0.2)

    def test_value_forms(self):
        self.assertEqual(MP.number("0.20"), 0.2)
        self.assertEqual(MP.number("3"), 3)
        self.assertEqual(MP.number("auto"), "auto")
        self.assertEqual(MP.number(0.55), 0.55)
        self.assertEqual(MP.fmt(3), "3")
        self.assertEqual(MP.fmt(0.35), "0.35")
        self.assertEqual(MP.fmt(1536.0), "1536")
        self.assertEqual(MP.fmt("auto"), "auto")

    def test_quant_of(self):
        self.assertEqual(MP.quant_of({"installer": {"quant": "UD-Q4_K_XL"}, "model_name": "m"}), "UD-Q4_K_XL")
        self.assertEqual(MP.quant_of({"model_name": "m"}), "m")
        self.assertEqual(MP.quant_of({}), "unknown")


class WriterRules(unittest.TestCase):
    def setUp(self):
        self.d = _scratch_root() / "writer" / self.id().rsplit(".", 1)[-1]
        if self.d.exists():
            shutil.rmtree(self.d)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_second_calibration_replaces_its_own_row_and_keeps_the_others(self):
        rows_a, _ = MP.rows_for_qfn({"model_name": "a"}, _result({"--pcie-frac": "0.20"}, confirm=CONFIRMED,
                                                                  default=DEFAULTS), build_stamp="stamp-a")
        rows_b, _ = MP.rows_for_qfn({"model_name": "b"}, _result({"--pool-workers": "3"}), build_stamp="stamp-a")
        MP.write_profile(self.d, DEVICE, MADE, rows_a, say=lambda *_: None)
        MP.write_profile(self.d, DEVICE, MADE, rows_b, say=lambda *_: None)
        data = MP.load_profile(MP.profile_path(self.d, DEVICE["key"]))
        self.assertEqual({r["quant"] for r in data["row"]}, {"a", "b"})
        again, _ = MP.rows_for_qfn({"model_name": "a"}, _result({"--spec-min-p": "0.30"}), build_stamp="stamp-a")
        MP.write_profile(self.d, DEVICE, MADE, again, say=lambda *_: None)
        data = MP.load_profile(MP.profile_path(self.d, DEVICE["key"]))
        row_a = next(r for r in data["row"] if r["quant"] == "a")
        self.assertEqual(row_a["values"], {"spec_min_p": 0.3})          # replaced, not merged
        self.assertTrue(any(r["quant"] == "b" for r in data["row"]))     # the other row kept

    def test_a_calibration_that_kept_no_winner_removes_the_old_row(self):
        rows, _ = MP.rows_for_qfn({"model_name": "a"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                  build_stamp="stamp-a")
        MP.write_profile(self.d, DEVICE, MADE, rows, say=lambda *_: None)
        path = MP.write_machine_profile({"model_name": "a"}, _result({}), directory=self.d, stamp="stamp-a",
                                        say=lambda *_: None, probe=False, key=DEVICE["key"])
        self.assertEqual(path, MP.profile_path(self.d, DEVICE["key"]))
        data = MP.load_profile(path)
        self.assertEqual(data.get("row", []), [])          # the old row is gone: no [[row]] at all

    def test_no_winners_and_no_file_writes_nothing(self):
        buf = io.StringIO()
        path = MP.write_machine_profile({"model_name": "a"}, _result({}), directory=self.d, stamp="stamp-a",
                                        say=lambda *_: print(*_, file=buf), probe=False)
        self.assertIsNone(path)
        self.assertFalse(MP.profile_path(self.d, "unknown").exists())
        self.assertIn("no profile written", buf.getvalue())

    def test_an_unreadable_file_is_replaced_with_one_line(self):
        self.d.mkdir(parents=True, exist_ok=True)
        MP.profile_path(self.d, DEVICE["key"]).write_text("this is not TOML", encoding="utf-8")
        buf = io.StringIO()
        rows, _ = MP.rows_for_qfn({"model_name": "a"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                  build_stamp="stamp-a")
        MP.write_profile(self.d, DEVICE, MADE, rows, say=lambda *_: print(*_, file=buf))
        self.assertIsNotNone(MP.load_profile(MP.profile_path(self.d, DEVICE["key"])))
        self.assertIn("not a readable schema-1 profile", buf.getvalue())

    def test_a_row_a_load_would_reject_never_survives_a_rewrite(self):
        stale = {"schema": 1, "device": DEVICE, "made_by": MADE,
                 "row": [{"family": "qfn", "quant": "old", "values": {"turbo": True}, "evidence": {}}]}
        MP.profile_path(self.d, DEVICE["key"]).parent.mkdir(parents=True, exist_ok=True)
        MP.profile_path(self.d, DEVICE["key"]).write_text(MP.render(DEVICE, MADE, stale["row"]), encoding="utf-8")
        rows, _ = MP.rows_for_qfn({"model_name": "a"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                  build_stamp="stamp-a")
        MP.write_profile(self.d, DEVICE, MADE, rows, say=lambda *_: None)
        data = MP.load_profile(MP.profile_path(self.d, DEVICE["key"]))
        self.assertEqual([r["quant"] for r in data["row"]], ["a"])

    def test_rows_for_qfn_maps_the_settings_and_rejects_the_rest(self):
        rows, notes = MP.rows_for_qfn({"model_name": "m"},
                                      _result({"--pcie-frac": "0.35", "--turbo": "1", "--chunk": "4"}),
                                      build_stamp="stamp-a")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["values"], {"pcie_frac": 0.35})       # the kept winner still applies
        self.assertEqual(len(notes), 2)                                 # each rejected key says one line
        self.assertTrue(any("turbo" in n and "lossy" in n for n in notes))
        self.assertTrue(any("--chunk" in n for n in notes))

    def test_gain_comes_from_the_confirm_remeasurement(self):
        rows, _ = MP.rows_for_qfn({"model_name": "m"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                  build_stamp="stamp-a")
        self.assertAlmostEqual(rows[0]["evidence"]["gain"], 0.0805)
        rows, _ = MP.rows_for_qfn({"model_name": "m"}, _result(WINNERS), build_stamp="stamp-a")
        self.assertNotIn("gain", rows[0]["evidence"])                   # nothing measured: nothing claimed
        same, _ = MP.rows_for_qfn({"model_name": "m"},
                                  _result({"--pcie-frac": "0.55", "--spec-min-p": "0.5"}, confirm=CONFIRMED,
                                          default=DEFAULTS), build_stamp="stamp-a")
        self.assertEqual(same[0]["values"], {"pcie_frac": 0.55, "spec_min_p": 0.5})
        self.assertNotIn("gain", same[0]["evidence"])                   # the pair IS the default: no gain claimed


class StaleStampIgnore(unittest.TestCase):
    """PLAN-p11-calib-profile step 1: "a stale build stamp = ignored with one log line"."""

    def _data(self, stamp="stamp-a", schema=1, key="nv:1eb8"):
        rows, _ = MP.rows_for_qfn({"model_name": "m"}, _result(WINNERS, confirm=CONFIRMED, default=DEFAULTS),
                                  build_stamp=stamp)
        device = dict(DEVICE, key=key)
        data = tomllib.loads(MP.render(device, dict(MADE, build_stamp=stamp), rows))
        data["schema"] = schema
        return data, rows

    def test_a_stale_stamp_is_ignored_with_one_line(self):
        data, _ = self._data(stamp="stamp-a")
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur="stamp-b", path="p.toml")
        self.assertFalse(ok)
        self.assertEqual(kept, [])
        self.assertEqual(len(lines), 1)
        self.assertIn("stamp-a", lines[0])
        self.assertIn("stamp-b", lines[0])
        self.assertIn("re-calibrated", lines[0])

    def test_a_matching_stamp_is_usable(self):
        data, rows = self._data(stamp="stamp-a")
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur="stamp-a")
        self.assertTrue(ok)
        self.assertEqual(kept, rows)
        self.assertEqual(lines, [])

    def test_an_unreadable_current_stamp_is_not_compared_with_one_line(self):
        data, rows = self._data(stamp="stamp-a")
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur=None)
        self.assertTrue(ok)
        self.assertEqual(kept, rows)
        self.assertEqual(len(lines), 1)
        self.assertIn("not compared", lines[0])

    def test_a_wrong_schema_is_ignored(self):
        data, _ = self._data(stamp="stamp-a", schema=2)
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur="stamp-a")
        self.assertFalse(ok)
        self.assertEqual(len(lines), 1)
        self.assertIn("schema", lines[0])

    def test_load_profile_refuses_a_wrong_schema(self):
        d = _scratch_root() / "schema"
        d.mkdir(parents=True, exist_ok=True)
        data, _ = self._data(stamp="stamp-a", schema=2)
        p = d / "x.toml"
        p.write_text(MP.render(DEVICE, MADE, data["row"]), encoding="utf-8")
        text = p.read_text(encoding="utf-8").replace("schema = 1", "schema = 2", 1)
        p.write_text(text, encoding="utf-8")
        self.assertIsNone(MP.load_profile(p))
        self.assertIsNone(MP.load_profile(d / "missing.toml"))

    def test_no_device_key_is_ignored(self):
        data, _ = self._data(stamp="stamp-a", key="")
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur="stamp-a")
        self.assertFalse(ok)
        self.assertEqual(len(lines), 1)
        self.assertIn("no device key", lines[0])

    def test_a_missing_file_is_one_line(self):
        ok, kept, lines = MP.validate_profile(None, build_stamp_cur="stamp-a", path="gone.toml")
        self.assertFalse(ok)
        self.assertEqual(len(lines), 1)
        self.assertIn("gone.toml", lines[0])

    def test_a_lossy_row_is_rejected_and_the_rest_still_applies(self):
        data, _ = self._data(stamp="stamp-a")
        good = data["row"][0]
        bad = {"family": "qfn", "quant": "bad", "values": {"pcie_frac": 0.2, "turbo": True}, "evidence": {}}
        data["row"] = [bad, good]
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur="stamp-a")
        self.assertTrue(ok)
        self.assertEqual(kept, [good])
        self.assertEqual(len(lines), 1)
        self.assertIn("turbo", lines[0])
        self.assertIn("the rest still applies", lines[0])

    def test_an_unknown_family_row_is_rejected(self):
        data, _ = self._data(stamp="stamp-a")
        data["row"] = [{"family": "zzz", "quant": "q", "values": {"pcie_frac": 0.2}, "evidence": {}}] + data["row"]
        ok, kept, lines = MP.validate_profile(data, build_stamp_cur="stamp-a")
        self.assertTrue(ok)
        self.assertEqual(len(kept), 1)
        self.assertIn("not a known engine family", lines[0])

    def test_tuning_args_on_a_stale_stamp_says_one_line_and_changes_nothing(self):
        d = _scratch_root() / "stale-load"
        shutil.rmtree(d, ignore_errors=True)
        data, _ = self._data(stamp="old-stamp")
        p = MP.profile_path(d, "nv:1eb8")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(MP.render(DEVICE, dict(MADE, build_stamp="old-stamp"), data["row"]), encoding="utf-8")
        buf = io.StringIO()
        with mock.patch.object(MP, "stamp_of", lambda exe=None: "new-stamp"):
            out = MP.tuning_args({"model_name": "m"}, ["--pack", "p"], directory=d, key="nv:1eb8",
                                 environ={}, say=lambda *a: print(*a, file=buf))
        self.assertEqual(out, ["--pack", "p"])
        self.assertEqual(len(buf.getvalue().strip().splitlines()), 1)
        self.assertIn("build stamp", buf.getvalue())


class Precedence(unittest.TestCase):
    """PLAN-p11-calib-profile step 3: compiled < profile < env (the config's own settings)."""

    def test_resolve_the_profile_wins_over_the_compiled_row(self):
        values, sources = MP.resolve(MP.COMPILED, {"spec_min_p": 0.7}, {})
        self.assertEqual(values["spec_min_p"], 0.7)
        self.assertEqual(sources["spec_min_p"], "profile")
        self.assertEqual(values["pcie_frac"], MP.COMPILED["pcie_frac"])
        self.assertEqual(sources["pcie_frac"], "compiled")

    def test_resolve_the_overrides_win_over_the_profile(self):
        values, sources = MP.resolve(MP.COMPILED, {"spec_min_p": 0.7}, {"spec_min_p": 0.3})
        self.assertEqual(values["spec_min_p"], 0.3)
        self.assertEqual(sources["spec_min_p"], "override")

    def test_resolve_each_field_takes_its_highest_tier(self):
        values, sources = MP.resolve(MP.COMPILED,
                                     {"pcie_frac": 0.2, "spec_min_p": 0.7, "cpu_workers": 12},
                                     {"prefill_pipe": 500})
        self.assertEqual((values["pcie_frac"], sources["pcie_frac"]), (0.2, "profile"))
        self.assertEqual((values["spec_min_p"], sources["spec_min_p"]), (0.7, "profile"))
        self.assertEqual((values["cpu_workers"], sources["cpu_workers"]), (12, "profile"))
        self.assertEqual((values["prefill_pipe"], sources["prefill_pipe"]), (500, "override"))

    def test_overrides_of_reads_the_flags_and_the_env_keys(self):
        over, where = MP.overrides_of(["--pack", "p", "--pcie-frac", "0.35", "--prefill-pipe", "auto"],
                                      {"SAGUARO_PREFILL_PIPE": "500"})
        self.assertEqual(over["pcie_frac"], 0.35)
        self.assertEqual(where["pcie_frac"], "config")
        self.assertEqual(over["prefill_pipe"], "auto")            # the flag wins over the env key
        self.assertEqual(where["prefill_pipe"], "config")
        over, where = MP.overrides_of(["--pack", "p"], {"SAGUARO_PREFILL_PIPE": "500"})
        self.assertEqual((over["prefill_pipe"], where["prefill_pipe"]), (500, "env"))
        over, where = MP.overrides_of(["--pack", "p"], {})
        self.assertEqual(over, {})

    def _profile_dir(self, name, values, quant="m", stamp="stamp-a"):
        d = _scratch_root() / name
        shutil.rmtree(d, ignore_errors=True)
        rows, _ = MP.rows_for_qfn({"model_name": quant}, {"settings": values, "report": {"tok_s": 78.0}},
                                  build_stamp=stamp)
        p = MP.profile_path(d, "nv:1eb8")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(MP.render(DEVICE, dict(MADE, build_stamp=stamp), rows), encoding="utf-8")
        return d

    def test_tuning_args_injects_the_profile_and_names_its_source(self):
        d = self._profile_dir("inject", {"--pcie-frac": "0.20", "--spec-min-p": "0.70"})
        buf = io.StringIO()
        out = MP.tuning_args({"model_name": "m"}, ["--pack", "p"], directory=d, key="nv:1eb8", stamp="stamp-a",
                             environ={}, say=lambda *a: print(*a, file=buf))
        self.assertEqual(out, ["--pack", "p", "--pcie-frac", "0.2", "--spec-min-p", "0.7"])
        line = buf.getvalue()
        self.assertIn("[saguaro] tuning: pcie_frac=0.2 (compiled the engine's own; profile", line)
        self.assertIn("spec_min_p=0.7 (compiled 0.5; profile", line)

    def test_tuning_args_leaves_a_config_named_value_alone(self):
        d = self._profile_dir("config-wins", {"--pcie-frac": "0.20", "--spec-min-p": "0.70"})
        buf = io.StringIO()
        out = MP.tuning_args({"model_name": "m"}, ["--pack", "p", "--pcie-frac", "0.35"], directory=d,
                             key="nv:1eb8", stamp="stamp-a", environ={}, say=lambda *a: print(*a, file=buf))
        self.assertEqual(out, ["--pack", "p", "--pcie-frac", "0.35", "--spec-min-p", "0.7"])
        self.assertIn("pcie_frac=0.35 (config; profile", buf.getvalue())
        self.assertIn("spec_min_p=0.7 (compiled 0.5; profile", buf.getvalue())

    def test_tuning_args_leaves_an_env_named_value_alone(self):
        d = self._profile_dir("env-wins", {"--prefill-pipe": "1536"})
        buf = io.StringIO()
        cfg = {"model_name": "m", "env": {"SAGUARO_PREFILL_PIPE": "500"}}
        out = MP.tuning_args(cfg, ["--pack", "p"], directory=d, key="nv:1eb8", stamp="stamp-a", environ={},
                             say=lambda *a: print(*a, file=buf))
        self.assertEqual(out, ["--pack", "p"])
        self.assertIn("prefill_pipe=500 (env; profile", buf.getvalue())

    def test_tuning_args_with_no_file_is_silent_and_unchanged(self):
        buf = io.StringIO()
        out = MP.tuning_args({"model_name": "m"}, ["--pack", "p"], directory=_scratch_root() / "empty",
                             key="nv:1eb8", stamp="stamp-a", environ={}, say=lambda *a: print(*a, file=buf))
        self.assertEqual(out, ["--pack", "p"])
        self.assertEqual(buf.getvalue(), "")

    def test_tuning_args_other_quant_is_not_applied(self):
        d = self._profile_dir("other-quant", {"--pcie-frac": "0.20"}, quant="other")
        buf = io.StringIO()
        out = MP.tuning_args({"model_name": "m"}, ["--pack", "p"], directory=d, key="nv:1eb8", stamp="stamp-a",
                             environ={}, say=lambda *a: print(*a, file=buf))
        self.assertEqual(out, ["--pack", "p"])
        self.assertEqual(buf.getvalue(), "")

    def test_tuning_args_the_ignore_switch_says_one_line(self):
        d = self._profile_dir("ignored", {"--pcie-frac": "0.20"})
        buf = io.StringIO()
        say = lambda *a: print(*a, file=buf)
        for cfg in ({"model_name": "m", "ignore_machine_profile": True},
                    {"model_name": "m", "settings": {"ignore_machine_profile": True}}):
            out = MP.tuning_args(cfg, ["--pack", "p"], directory=d, key="nv:1eb8", stamp="stamp-a",
                                 environ={}, say=say)
            self.assertEqual(out, ["--pack", "p"])
        self.assertEqual(buf.getvalue().count("ignore_machine_profile"), 2)

    def test_tuning_args_repeatable_leaves_the_args_alone(self):
        d = self._profile_dir("repeatable", {"--pcie-frac": "0.20"})
        buf = io.StringIO()
        out = MP.tuning_args({"model_name": "m"}, ["--pack", "p"], directory=d, key="nv:1eb8", stamp="stamp-a",
                             environ={}, say=lambda *a: print(*a, file=buf), repeatable=True)
        self.assertEqual(out, ["--pack", "p"])
        self.assertEqual(buf.getvalue(), "")

    def test_ignore_machine_profile_reads_both_forms(self):
        self.assertTrue(MP.ignore_machine_profile({"ignore_machine_profile": True}))
        self.assertTrue(MP.ignore_machine_profile({"settings": {"ignore_machine_profile": True}}))
        self.assertFalse(MP.ignore_machine_profile({"ignore_machine_profile": False}))
        self.assertFalse(MP.ignore_machine_profile({"settings": {"ignore_machine_profile": False}}))
        self.assertFalse(MP.ignore_machine_profile({}))
        self.assertFalse(MP.ignore_machine_profile(None))


class DeviceKeyAndStamp(unittest.TestCase):
    def _fake_sysfs(self, name, cards):
        base = _scratch_root() / "sysfs" / name
        shutil.rmtree(base, ignore_errors=True)
        for i, (vendor, device) in enumerate(cards):
            dev = base / f"card{i}" / "device"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text(vendor + "\n", encoding="utf-8")
            (dev / "device").write_text(device + "\n", encoding="utf-8")
        return str(base)

    def test_one_card(self):
        k = MP.device_key(drm=self._fake_sysfs("one", [("0x10de", "0x1eb8")]))
        self.assertEqual(k, "nv:1eb8")

    def test_the_same_card_twice(self):
        k = MP.device_key(drm=self._fake_sysfs("two", [("0x10de", "0x1eb8"), ("0x10de", "0x1eb8")]))
        self.assertEqual(k, "nv:1eb8x2")

    def test_a_mixed_set_sorts(self):
        k = MP.device_key(drm=self._fake_sysfs("mixed", [("0x10de", "0x2236"), ("0x10de", "0x1eb8")]))
        self.assertEqual(k, "nv:1eb8+2236")

    def test_non_nvidia_cards_are_not_the_key(self):
        k = MP.device_key(drm=self._fake_sysfs("amd", [("0x1002", "0x9730")]))
        self.assertEqual(k, "unknown")

    def test_no_cards_synthesizes_and_says_once(self):
        buf = io.StringIO()
        k = MP.device_key(drm=self._fake_sysfs("none", []), say=lambda *a: print(*a, file=buf))
        self.assertEqual(k, "unknown")
        self.assertEqual(len(buf.getvalue().strip().splitlines()), 1)
        self.assertIn("synthesized", buf.getvalue())

    def test_no_probe_no_say(self):
        self.assertEqual(MP.device_key(probe=False), "unknown")

    def test_stamp_of_reads_the_record_beside_the_engine(self):
        base = _scratch_root() / "stamp"
        shutil.rmtree(base, ignore_errors=True)
        (base / "qfn").mkdir(parents=True)
        (base / "qfn" / "saguaro-qfn").write_text("", encoding="utf-8")     # the engine's place-holder
        (base / "saguaro-qfn.stamp").write_text(json.dumps({"stamp": "abc123", "target": "saguaro-qfn"}),
                                                encoding="utf-8")
        self.assertEqual(MP.stamp_of(base / "qfn" / "saguaro-qfn"), "abc123")
        self.assertIsNone(MP.stamp_of(base / "qfn" / "nothing-here"))
        self.assertIsNone(MP.stamp_of(None))


if __name__ == "__main__":
    unittest.main()