"""P125q: the elastic expert tail's mlock, and the kernel memory tune beside it (mem-tune, Avalon BRIEF 3).
(1) The systemd service docs' unit carries LimitMEMLOCK=infinity and the section says why.  (2) saguaro.sh raises
the soft memory-lock limit to the hard one at start and says ONCE, with the one-line fix, when even the hard limit
is under 8 GiB (qfn_fit's smallest tier) - the logic runs here through fake uname/ulimit shells, and a non-Linux
start touches nothing.  (3) The three vm sysctls: saguaro.py's mem_tune_check warns once naming them and
--tune-memory when any is unset, and only --tune-memory writes them to /etc/sysctl.d/99-saguaro-mem.conf with
sudo - run here over a fake /proc/sys; the setup calls it beside the memlock check and the flag exists.

    python -m unittest tools.test_setup_memlock -v
"""
import inspect
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import saguaro as SG  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SETUP = (ROOT / "docs" / "SETUP.md").read_text(encoding="utf-8")
SH = (ROOT / "saguaro.sh").read_text(encoding="utf-8")
PY = (ROOT / "saguaro.py").read_text(encoding="utf-8")
RAISE = re.search(r"raise_memlock\(\) \{.*?\n\}", SH, re.S)


class UnitText(unittest.TestCase):
    def section(self):
        m = re.search(r"## Running Saguaro as a systemd service\n(.*?)(?=\n## )", SETUP, re.S)
        self.assertIsNotNone(m, "the systemd service section of docs/SETUP.md")
        return m.group(1)

    def test_the_unit_line_is_in_the_service_section_of_the_unit(self):
        sec = self.section()
        unit = re.search(r"```ini\n(.*?)```", sec, re.S).group(1)
        svc = unit[unit.index("[Service]"):unit.index("[Install]")]
        self.assertIn("LimitMEMLOCK=infinity", svc)          # (the fix itself, inside [Service])
        self.assertIn("saguaro.sh", svc)                     # (the unit runs saguaro.sh - the start step 2 wraps)

    def test_the_section_says_why(self):
        sec = self.section()
        self.assertIn("Memory-lock limit.", sec)             # (the docs say so, not only the unit)
        self.assertIn("mlock failed (raise ulimit -l)", sec)  # (the line the user sees without it)
        self.assertGreaterEqual(sec.count("LimitMEMLOCK=infinity"), 2)   # (the unit AND the bullet)


class SaguaroShRaises(unittest.TestCase):
    """raise_memlock's logic, run through a scripted `sh`: uname/ulimit are fake shell functions; every
    `ulimit -Sl VALUE` the function makes is logged, and its whole stdout is the warning (if any)."""

    def run_raise(self, os_name, soft, hard):
        self.assertIsNotNone(RAISE, "raise_memlock() { ... } in saguaro.sh")
        with tempfile.TemporaryDirectory() as t:
            log = Path(t, "calls")
            script = (
                "uname() { echo " + os_name + "; }\n"
                "ulimit() {\n"
                "  case \"$1\" in\n"
                "    -Sl) if [ \"$#\" -gt 1 ]; then echo \"set $2\" >> '" + str(log) + "'; else echo " + soft + "; fi ;;\n"
                "    -Hl) echo " + hard + " ;;\n"
                "  esac\n"
                "}\n" + RAISE.group(0) + "\nraise_memlock\n")
            p = subprocess.run(["sh", "-c", script], capture_output=True, text=True, timeout=30)
            calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout, calls

    def test_the_script_calls_it_at_start(self):
        after = SH.split(RAISE.group(0), 1)[1].split("\n", 2)[1]   # the line right after the definition
        self.assertTrue(after.startswith("raise_memlock"), "saguaro.sh calls raise_memlock beside the definition")

    def test_a_non_linux_start_touches_nothing(self):
        out, calls = self.run_raise("Darwin", "64", "8192")
        self.assertEqual(calls, [])
        self.assertEqual(out, "")

    def test_a_soft_limit_under_the_hard_one_is_raised_to_it(self):
        out, calls = self.run_raise("Linux", "64", "unlimited")    # (the defaults'-era 64 KiB soft, unlimited hard)
        self.assertEqual(calls, ["set unlimited"])                 # (soft -> hard, what prlimit wraps do)
        self.assertEqual(out, "")                                  # (unlimited hard: never too low, nothing said)

    def test_a_hard_limit_under_the_smallest_tier_warns_once_with_the_fix(self):
        out, calls = self.run_raise("Linux", "64", "8192")         # (new systemd's 8 MiB hard: unraisable)
        self.assertEqual(calls, ["set 8192"])
        self.assertIn("8192 KiB", out)                             # (the hard limit, as ulimit -l shows it)
        self.assertIn("ulimit -l", out)
        self.assertIn("memlock unlimited", out)                    # (the one-line fix: a limits.conf line...)
        self.assertIn("/etc/security/limits.conf, then log out and in", out)
        self.assertIn("LimitMEMLOCK=infinity", out)                # (... and the systemd one)
        self.assertEqual(out.count("hard memory-lock limit"), 1)   # (said ONCE)

    def test_a_hard_limit_at_or_over_the_smallest_tier_says_nothing(self):
        for hard in ("8388608", "74448896"):                       # (8 GiB - qfn_fit's max(8, RAM - spare) - up)
            out, calls = self.run_raise("Linux", "64", hard)
            self.assertEqual(calls, ["set " + hard])               # (still raised to the hard limit)
            self.assertEqual(out, "")

    def test_just_under_the_smallest_tier_warns(self):
        out, _ = self.run_raise("Linux", "8388607", "8388607")     # (8 GiB minus 1 KiB, soft == hard)
        self.assertIn("8388607 KiB", out)

    def test_an_unlimited_soft_and_hard_says_and_does_nothing(self):
        out, calls = self.run_raise("Linux", "unlimited", "unlimited")
        self.assertEqual(calls, [])
        self.assertEqual(out, "")


class MemTune(unittest.TestCase):
    """mem_tune_check over a fake /proc/sys (tempdir with vm/<key paths>): the three settings' wanted values, the
    one warning naming them and --tune-memory, the sudo write only under write=True, nothing on Windows."""

    GOOD = {"vm.compaction_proactiveness": "0", "vm.watermark_boost_factor": "0", "vm.watermark_scale_factor": "30"}

    def sysdir(self, values):
        t = tempfile.TemporaryDirectory()
        for key, val in values.items():
            p = Path(t.name, key.replace(".", "/"))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(val + "\n", encoding="utf-8")
        self.addCleanup(t.cleanup)
        return t.name

    def check(self, values, write=False, win=False, platform="linux"):
        warns, oks, runs = [], [], []
        with patch.object(SG, "warn", lambda m: warns.append(m)), \
                patch.object(SG, "ok", lambda m: oks.append(m)), \
                patch.object(SG, "run", lambda cmd, **kw: runs.append(cmd)), \
                patch.object(SG, "WIN", win), \
                patch.object(SG.sys, "platform", platform):
            SG.mem_tune_check(write, self.sysdir(values))
        return warns, oks, runs

    def test_all_set_and_nothing_asked_says_nothing(self):
        warns, oks, runs = self.check(self.GOOD)
        self.assertEqual((warns, oks, runs), ([], [], []))

    def test_all_set_and_tune_memory_says_already_set(self):
        _, oks, runs = self.check(self.GOOD, write=True)
        self.assertEqual(runs, [])                            # (nothing to write: sudo does not run)
        self.assertEqual(len(oks), 1)
        self.assertIn("/etc/sysctl.d/99-saguaro-mem.conf", oks[0])

    def test_missing_warns_once_naming_them_and_the_flag(self):
        vals = dict(self.GOOD, **{"vm.watermark_boost_factor": "15000"})
        warns, oks, runs = self.check(vals)
        self.assertEqual((oks, runs), ([], []))               # (a plain setup writes nothing)
        self.assertEqual(len(warns), 1)
        self.assertIn("vm.watermark_boost_factor=0", warns[0])   # (the wanted value, the missing one named)
        self.assertNotIn("vm.compaction_proactiveness", warns[0])  # (the set ones stay out of the line)
        self.assertNotIn("15000", warns[0])                      # (this PC's current value: not said, the fix is)
        self.assertIn("--tune-memory", warns[0])
        self.assertIn("/etc/sysctl.d/99-saguaro-mem.conf", warns[0])

    def test_tune_memory_writes_with_sudo_and_applies_the_file(self):
        vals = dict(self.GOOD, **{"vm.compaction_proactiveness": "10000"})
        warns, oks, runs = self.check(vals, write=True)
        self.assertEqual(warns, [])
        self.assertTrue(oks and "sudo" in oks[0])
        self.assertEqual(len(runs), 1)
        cmd = runs[0]
        self.assertEqual(cmd[0], "sudo")
        self.assertIn("vm.compaction_proactiveness = 0", cmd[-1])   # (the key = wanted line, the file's own shape)
        self.assertIn("vm.watermark_boost_factor = 0", cmd[-1])
        self.assertIn("vm.watermark_scale_factor = 30", cmd[-1])
        self.assertIn("/etc/sysctl.d/99-saguaro-mem.conf", cmd[-1])
        self.assertIn("sysctl -q -p", cmd[-1])                       # (applied once, not only written)

    def test_an_unreadable_setting_counts_as_missing(self):
        vals = {k: v for k, v in self.GOOD.items() if k != "vm.watermark_scale_factor"}
        warns, _, runs = self.check(vals)
        self.assertEqual(len(warns), 1)
        self.assertIn("vm.watermark_scale_factor=30", warns[0])
        self.assertEqual(runs, [])

    def test_windows_says_nothing(self):
        warns, oks, runs = self.check({"vm.compaction_proactiveness": "0"}, win=True)
        self.assertEqual((warns, oks, runs), ([], [], []))

    def test_the_setup_calls_it_beside_the_memlock_check(self):
        lines = PY.splitlines()
        i = [n for n, l in enumerate(lines) if 'memlock_tier_warn(lay["resident_budget_gib"])' in l]
        self.assertTrue(i, "the memlock check in set_up_qfn")
        near = "\n".join(lines[i[0] + 1:i[0] + 5])              # (the lines right after it)
        self.assertIn("mem_tune_check(", near)                  # (the tune's check)
        self.assertIn("tune_memory", near)                      # (--tune-memory reaches it)

    def test_the_flag_exists(self):
        self.assertRegex(PY, r'add_argument\("--tune-memory"')

    def test_the_default_sysdir_is_the_proc_sys_root(self):
        # (REVIEW-RESULT finding 2: the default is what runs - no caller passes a sysdir.  The knobs live at
        #  /proc/sys/vm/<key>, so the default must be the /proc/sys root; a /proc/sys/vm default would double the
        #  vm segment - Path(sysdir, key.replace('.', '/')) - and read /proc/sys/vm/vm/<key>, which never exists)
        for fn in (SG.mem_tune_current, SG.mem_tune_missing, SG.mem_tune_check):
            d = inspect.signature(fn).parameters["sysdir"].default
            self.assertEqual(d, "/proc/sys", fn.__name__ + "'s default sysdir")
            for key, _ in SG.MEM_TUNE_SYSCTLS:
                self.assertEqual(Path(d, key.replace(".", "/")),
                                 Path("/proc/sys", "vm", key.split(".", 1)[1]),
                                 key + ": the default must resolve to the real /proc/sys/vm/<key>")


class NeverSwapDocs(unittest.TestCase):
    """The systemd service section's never-swap scope option (mem-tune, BRIEF 3 step 2)."""

    def section(self):
        m = re.search(r"## Running Saguaro as a systemd service\n(.*?)(?=\n## )", SETUP, re.S)
        self.assertIsNotNone(m, "the systemd service section of docs/SETUP.md")
        return m.group(1)

    def test_the_scope_option_is_in_the_service_section(self):
        sec = self.section()
        self.assertIn("MemorySwapMax=0", sec)                   # (the scope that never swaps)
        self.assertIn("systemd-run", sec)                       # (how: the launcher's shape, no root needed)
        self.assertIn("--tune-memory", sec)                     # (the kernel-side half, said beside it)

    def test_troubleshooting_names_the_stall_and_both_fixes(self):
        ts = (ROOT / "docs" / "TROUBLESHOOTING.md").read_text(encoding="utf-8")
        self.assertIn("0.5-2.5 s", ts)                           # (the stall's step, in seconds)
        self.assertIn("--tune-memory", ts)                       # (fix 1: the kernel settings)
        self.assertIn("vm.watermark_scale_factor=30", ts)        # (the three, named)
        self.assertIn("MemorySwapMax=0", ts)                     # (fix 2: the never-swap scope)
        self.assertIn("Avalon (MIT)", ts)                        # (the credit)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
