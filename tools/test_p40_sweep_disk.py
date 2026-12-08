#!/usr/bin/env python3
"""tools/test_p40_sweep_disk.py - PLAN-s1-sweep-disk, no card and no model: the P40 sweep harness
(tools/card_tests/p40_sweep.sh) run from Paul's production install left 189 GB of sessions.* folders in
engines/qfn/p40-sweep (run1 69 GB, run2 111 GB, ~74 folders of ~1.5 GB) and took the box's disk to 99%.
The three guards, tested with bash -n, the option parser driven through --dry-run (which exits before the
card guard, so no nvidia-smi, no llama-swap, no server, no model) and the cleanup / space functions
extracted from the script and run in a temp dir:

  * the default --out lives OUTSIDE the tree the script runs from (${XDG_CACHE_HOME:-$HOME/.cache}/
    saguaro-sweep/<time>), and an --out whose path or any parent holds saguaro.py next to a saguaro-*.json
    (an install) is refused unless --out-inside - while an --out inside a plain checkout stays allowed
    (tools/test_p40_sweep_report.py depends on that);
  * an arm's sessions.* folder goes the moment the arm is done, and finish() - wired to EXIT, INT and TERM -
    removes every one of them, so Ctrl-C cannot leave folders behind; only logs, configs and runs.jsonl stay;
  * before a single server starts, space_gate refuses (one line) when the filesystem under --out cannot hold
    TOTAL arms x the session size the config can write (session_size_estimate reads the config's own session
    folder; 20 GB per arm when it says nothing), and the run ends by printing its folder's byte count.

    /opt/llm/saguaro/.venv/bin/python tools/test_p40_sweep_disk.py    (or python3; needs bash and df)"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SWEEP = ROOT / "tools" / "card_tests" / "p40_sweep.sh"
SCRATCH = ROOT / "scratch" / ("test-p40-sweep-disk-%d" % os.getpid())


def script_text():
    return SWEEP.read_text(encoding="utf-8")


def bash_fn(name):
    """the named function's exact text, taken from the script so the harness runs the shipped code."""
    m = re.search(r"^%s\(\) \{.*?^\}" % re.escape(name), script_text(), re.M | re.S)
    assert m, "no %s() in p40_sweep.sh" % name
    return m.group(0)


def harness(fns, setup, call):
    """bash with the named script functions sourced, `setup` lines run first, then `call`.  cwd is the repo
    root: session_size_model imports tools/gguf_reader.py by that relative path, as the script itself does."""
    body = "set -u -o pipefail\n" + "\n".join(bash_fn(f) for f in fns) + "\n" + setup + "\n" + call
    return subprocess.run(["bash", "-c", body], capture_output=True, text=True, timeout=60, cwd=str(ROOT))


def sweep(args, env=None, drop=()):
    """the script itself, driven from the repo root the way every caller runs it.  `drop` names environment
    variables to REMOVE (issue #4's systemd-run box has no HOME at all)."""
    e = dict(os.environ, PYTHON=sys.executable)
    e.update(env or {})
    for k in drop:
        e.pop(k, None)
    return subprocess.run(["bash", str(SWEEP)] + args, capture_output=True, text=True,
                          timeout=120, cwd=str(ROOT), env=e)


class SweepDiskTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)
        SCRATCH.mkdir(parents=True)
        (SCRATCH / "fake.json").write_text("{}", encoding="utf-8")   # --dry-run only needs the file to exist

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)

    # ---- bash -n ---------------------------------------------------------------------------------------------
    def test_sweep_script_is_bash_clean(self):
        subprocess.run(["bash", "-n", str(SWEEP)], check=True)

    # ---- step 1: the default --out and the install refusal ---------------------------------------------------
    def test_default_out_is_the_cache_folder_outside_the_tree(self):
        cache = SCRATCH / "cache"
        cache.mkdir()
        p = sweep(["--dry-run"], env={"CFG": str(SCRATCH / "fake.json"), "XDG_CACHE_HOME": str(cache)})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        m = re.search(r"out: (\S+)\n", p.stdout)
        self.assertIsNotNone(m, p.stdout)
        self.assertRegex(m.group(1), re.escape(str(cache)) + r"/saguaro-sweep/\d{8}-\d{6}$")

    def fake_install(self, name="install"):
        inst = SCRATCH / name
        inst.mkdir(parents=True, exist_ok=True)
        (inst / "saguaro.py").write_text("", encoding="utf-8")
        (inst / "saguaro-fake.json").write_text("{}", encoding="utf-8")
        return inst

    def test_out_inside_an_install_is_refused(self):
        inst = self.fake_install()
        p = sweep(["--dry-run", "--out", str(inst / "sweep")], env={"CFG": str(SCRATCH / "fake.json")})
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("--out-inside", p.stderr)
        self.assertIn(str(inst), p.stderr)          # names the install it refused to write into
        self.assertFalse((inst / "sweep").exists())  # and wrote nothing

    def test_out_inside_an_install_allowed_with_out_inside(self):
        inst = self.fake_install("install-allowed")
        p = sweep(["--dry-run", "--out", str(inst / "sweep"), "--out-inside"],
                  env={"CFG": str(SCRATCH / "fake.json")})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("out: " + str(inst / "sweep"), p.stdout)

    def test_out_inside_a_plain_checkout_stays_allowed(self):
        # tools/test_p40_sweep_report.py passes --out scratch/...: a checkout has saguaro.py but no
        # saguaro-*.json beside it, so it is not an install and must keep working
        p = sweep(["--dry-run", "--out", str(SCRATCH / "plain-out")], env={"CFG": str(SCRATCH / "fake.json")})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    # ---- step 2: the session folders -------------------------------------------------------------------------
    def seeded_sweep_dir(self, name):
        d = SCRATCH / name
        for sess in ("sessions.111-a", "sessions.222-b"):
            (d / sess / "conv").mkdir(parents=True)
            (d / sess / "conv" / "slot-0.bin").write_bytes(b"x" * 512)
        (d / "runs.jsonl").write_text("{}", encoding="utf-8")
        (d / "serve-1-1-off.log").write_text("log", encoding="utf-8")
        (d / "cfg").mkdir()
        return d

    def test_sessions_cleanup_all_keeps_logs_and_report(self):
        d = self.seeded_sweep_dir("sweep1")
        p = harness(["sessions_cleanup_all"], 'DIR="%s"' % d, "sessions_cleanup_all")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse((d / "sessions.111-a").exists())
        self.assertFalse((d / "sessions.222-b").exists())
        for keep in ("runs.jsonl", "serve-1-1-off.log", "cfg"):
            self.assertTrue((d / keep).exists(), keep)

    def test_ctrl_c_trap_removes_every_session_folder(self):
        d = self.seeded_sweep_dir("sweep2")
        p = harness(["port_pids", "cleanup", "sessions_cleanup_all", "finish"],
                    'DIR="%s"\nLOCK_DONE=""\ntrap finish EXIT\ntrap \'finish; exit 130\' INT\n' % d,
                    "kill -INT $$\necho NOT-REACHED")
        self.assertEqual(p.returncode, 130, p.stdout + p.stderr)
        self.assertNotIn("NOT-REACHED", p.stdout)
        self.assertFalse((d / "sessions.111-a").exists())
        self.assertFalse((d / "sessions.222-b").exists())
        self.assertTrue((d / "runs.jsonl").exists())

    def test_traps_are_wired_and_the_old_mmin_line_is_gone(self):
        src = script_text()
        self.assertIn("trap finish EXIT", src)
        self.assertRegex(src, r"trap 'finish; exit 130' INT")
        self.assertRegex(src, r"trap 'finish; exit 143' TERM")
        self.assertIn("sessions_cleanup_all\n}", src)          # finish() ends by clearing the session folders
        self.assertGreaterEqual(src.count('rm -rf "$sess"'), 2)  # run_one AND warm_run drop their own folder
        self.assertNotIn("-mmin +10", src)                      # the 10-min-only sweep of other runs is gone

    # ---- step 3: the space gate and the folder byte count ------------------------------------------------------
    def test_space_gate_refuses_with_one_line_and_passes_with_room(self):
        p = harness(["space_gate"], "", 'space_gate "%s" 1000000000000000000 "test why"' % SCRATCH)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(len([ln for ln in p.stdout.splitlines() if ln.strip()]), 1)
        self.assertIn("STOP:", p.stdout)
        self.assertIn("point --out at a filesystem with room", p.stdout)
        p = harness(["space_gate"], "", 'space_gate "%s" 1 "test why"' % SCRATCH)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(p.stdout.strip(), "")

    def fake_cfg_with_sessions(self, name, sess_files):
        d = SCRATCH / name
        sess = d / "sessions"
        sess.mkdir(parents=True)
        for fname, size in sess_files.items():
            f = sess / fname
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"z" * size)
        cfg = d / "saguaro-x.json"
        cfg.write_text(json.dumps({"args": ["--model", "m.gguf", "--session-dir", "sessions"]}), encoding="utf-8")
        return cfg

    def test_session_size_estimate_reads_the_configs_own_session_folder(self):
        cfg = self.fake_cfg_with_sessions("cfgsess", {"conv1/slot-0.bin": 1234, "conv1/slot-0.meta": 90})
        p = harness(["session_size_estimate"],
                    'PYTHON="%s"\nCFG_SRC="%s"' % (sys.executable, cfg), "session_size_estimate")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(p.stdout.strip(), "1234")   # the biggest single file: one conversation's slot

    def test_session_size_estimate_says_unknown_without_a_session_folder(self):
        d = SCRATCH / "cfgsess-none"
        d.mkdir(parents=True)
        cfg = d / "saguaro-y.json"
        cfg.write_text(json.dumps({"args": ["--model", "m.gguf"]}), encoding="utf-8")
        p = harness(["session_size_estimate"],
                    'PYTHON="%s"\nCFG_SRC="%s"' % (sys.executable, cfg), "session_size_estimate")
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(p.stdout.strip(), "")       # the caller then uses the 20 GB fallback

    def test_run_folder_bytes_counts_the_folder(self):
        d = SCRATCH / "counted"
        d.mkdir()
        (d / "runs.jsonl").write_bytes(b"q" * 4096)
        p = harness(["run_folder_bytes"], "", 'run_folder_bytes "%s"' % d)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertRegex(p.stdout.strip(), r"^\d+$")
        self.assertGreaterEqual(int(p.stdout.strip()), 4096)

    def test_the_end_print_and_the_gate_call_are_in_the_script(self):
        src = script_text()
        self.assertIn('space_gate "$DIR" "$(( TOTAL * PER_SESSION ))"', src)
        self.assertIn('holds $(run_folder_bytes "$DIR") bytes', src)


class SweepHomeTest(unittest.TestCase):
    """issue #4's comment (1.3.4): under systemd-run the script stopped at "HOME: unbound variable" on the line
    that built the default --out.  HOME is not always in the environment, so the default now falls back to the
    passwd entry's own home folder, and with no HOME and no XDG_CACHE_HOME it says so and asks for --out DIR
    rather than guessing a path under "/"."""

    @classmethod
    def setUpClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)
        SCRATCH.mkdir(parents=True)
        (SCRATCH / "fake.json").write_text("{}", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)

    def test_a_missing_home_still_runs_with_an_explicit_out(self):
        p = sweep(["--dry-run", "--out", str(SCRATCH / "nohome-out")],
                  env={"CFG": str(SCRATCH / "fake.json")}, drop=("HOME", "XDG_CACHE_HOME"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("out: " + str(SCRATCH / "nohome-out"), p.stdout)
        self.assertNotIn("unbound variable", p.stdout + p.stderr)

    def test_a_missing_home_falls_back_to_the_passwd_entry(self):
        p = sweep(["--dry-run"], env={"CFG": str(SCRATCH / "fake.json")}, drop=("HOME", "XDG_CACHE_HOME"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("NOTE: HOME is not set", p.stdout)
        m = re.search(r"out: (\S+)/saguaro-sweep/\d{8}-\d{6}\n", p.stdout)
        self.assertIsNotNone(m, p.stdout)
        self.assertTrue(Path(m.group(1)).is_absolute(), m.group(1))

    def test_xdg_cache_home_alone_is_enough(self):
        cache = SCRATCH / "cache"
        cache.mkdir()
        p = sweep(["--dry-run"], env={"CFG": str(SCRATCH / "fake.json"), "XDG_CACHE_HOME": str(cache)},
                  drop=("HOME",))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("out: " + str(cache / "saguaro-sweep"), p.stdout)
        self.assertNotIn("NOTE: HOME is not set", p.stdout)

    def test_no_home_and_no_passwd_entry_asks_for_out(self):
        """getent AND /etc/passwd both unreadable: the default cannot be worked out, so the script says so and
        asks for --out DIR instead of guessing a path under "/" (the awk stand-in only fails the passwd lookup,
        so the script's other awk uses keep working)."""
        bin_dir = SCRATCH / "nobin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        real_awk = shutil.which("awk") or "/usr/bin/awk"
        (bin_dir / "getent").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        (bin_dir / "awk").write_text('#!/bin/sh\n[ "$1" = "-F:" ] && exit 1\nexec %s "$@"\n' % real_awk,
                                     encoding="utf-8")
        for tool in ("getent", "awk"):
            (bin_dir / tool).chmod(0o755)
        p = harness(["default_out"],
                    'export PATH="%s:$PATH"\nunset HOME XDG_CACHE_HOME\n' % bin_dir,
                    "default_out; echo rc=$?")
        self.assertIn("rc=1", p.stdout)
        self.assertIn("--out DIR", p.stdout)
        self.assertNotIn("unbound variable", p.stdout)


class SweepDiskSizeTest(unittest.TestCase):
    """issue #4's comment (1.3.4): on a fresh install the config's session folder is empty, so the disk gate was
    left with its flat 20 GB a run - 40 arms x 20 GB = 800 GB against 383 GB free - and the sweep never started.
    ONE arm's size is now READ: the config's own session folder when it holds files, else the config's context x
    the model's K/V per token; only when neither reads does the flat figure stand, and then WHY says it assumed
    one.  The K/V rows come from the model's own GGUF (tools/gguf_reader.py), so a synthetic one decides the
    test - no card, no model download, no engine."""

    @classmethod
    def setUpClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)
        SCRATCH.mkdir(parents=True)
        sys.path.insert(0, str(ROOT / "tools"))
        import numpy as np
        from gguf_writer import GGUFWriter
        gg = SCRATCH / "gguf"
        gg.mkdir()
        # Qwen4's spelling: one attn_k and one attn_v per full-attention layer, [kv_heads*head_dim, hidden]
        w = GGUFWriter()
        w.add("general.architecture", "qwen4exp")
        for i in range(10):
            w.add_f32("blk.%d.attn_k.weight" % i, np.zeros((512, 2048), dtype=np.float32))
            w.add_f32("blk.%d.attn_v.weight" % i, np.zeros((512, 2048), dtype=np.float32))
        w.add_f32("blk.0.attn_output.weight", np.zeros((2048, 2048), dtype=np.float32))
        w.write(gg / "kv.gguf")
        # Flash-Next's fused spelling: attn_qkv carries Q as well, so counting it whole over-estimates
        w2 = GGUFWriter()
        w2.add("general.architecture", "qwen3next")
        for i in range(12):
            w2.add_f32("blk.%d.attn_qkv.weight" % i, np.zeros((1536, 2048), dtype=np.float32))
        w2.write(gg / "fused.gguf")
        (SCRATCH / "empty-sess").mkdir()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)

    def size_of(self, name, cfg, maxctx):
        p = harness(["session_size_estimate", "session_size_model", "session_size_of"],
                    'PYTHON="%s"\nCFG_SRC="%s"\nMAXCTX=%s\n' % (sys.executable, cfg, maxctx),
                    "session_size_of\nprintf '%s\\n%s\\n' \"$PER_SESSION\" \"$WHY\"")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 2, p.stdout)
        return int(lines[0]), lines[1]

    def cfg(self, name, model, ctx=32768, sess="empty-sess"):
        c = SCRATCH / ("%s.json" % name)
        c.write_text(json.dumps({"args": ["--native", model, "--max-context", str(ctx),
                                          "--session-dir", sess], "gpu": 0}), encoding="utf-8")
        return c

    def test_the_models_kv_rows_size_an_arm_when_the_session_folder_is_empty(self):
        """10 full-attention layers x (512 K + 512 V) rows x 4 B (F32) = 40960 B a token, over the biggest
        context the sweep reads, 2x for the token ids and the metadata - not a flat 20 GB."""
        cfg = self.cfg("kv", "gguf/kv.gguf", ctx=8192)
        per, why = self.size_of("kv", cfg, 8192)
        self.assertEqual(per, 8192 * 40960 * 2)
        self.assertIn("40960 B of K/V a token", why)
        self.assertIn("8192 tokens", why)
        self.assertNotIn("ASSUMED", why)

    def test_the_configs_context_is_the_bigger_of_the_two(self):
        """the config's own --max-context bounds the arm even when the sweep reads a smaller CONTEXTS= list."""
        cfg = self.cfg("kvctx", "gguf/kv.gguf", ctx=65536)
        per, _why = self.size_of("kvctx", cfg, 4096)
        self.assertEqual(per, 65536 * 40960 * 2)

    def test_a_fused_qkv_is_flagged_as_an_over_estimate(self):
        cfg = self.cfg("fused", "gguf/fused.gguf", ctx=4096)
        per, why = self.size_of("fused", cfg, 4096)
        self.assertEqual(per, 4096 * (12 * 1536 * 4) * 2)
        self.assertIn("over-estimate", why)

    def test_the_configs_own_session_folder_still_wins(self):
        sess = SCRATCH / "realsess" / "conv"
        sess.mkdir(parents=True)
        (sess / "slot-0.bin").write_bytes(b"z" * 4096)
        cfg = self.cfg("real", "gguf/kv.gguf", ctx=8192, sess=str(SCRATCH / "realsess"))
        per, why = self.size_of("real", cfg, 8192)
        self.assertEqual(per, 4096)
        self.assertIn("the config's own session folder", why)

    def test_nothing_to_read_falls_back_to_the_flat_20_gb_and_says_it_assumed(self):
        cfg = SCRATCH / "none.json"
        cfg.write_text(json.dumps({"args": ["--session-dir", "empty-sess"], "gpu": 0}), encoding="utf-8")
        per, why = self.size_of("none", cfg, 8192)
        self.assertEqual(per, 20 * 1024 * 1024 * 1024)
        self.assertIn("ASSUMED 20 GB a run", why)

    def test_a_model_that_does_not_read_falls_back_and_says_so(self):
        cfg = self.cfg("missing", "gguf/nope.gguf", ctx=8192)
        per, why = self.size_of("missing", cfg, 8192)
        self.assertEqual(per, 20 * 1024 * 1024 * 1024)
        self.assertIn("ASSUMED 20 GB a run", why)

    def test_the_gate_prints_the_assumption_and_the_total(self):
        src = script_text()
        self.assertIn('echo "disk: one arm\'s session folder is $PER_SESSION bytes ($WHY); $TOTAL arms', src)
        self.assertIn("session_size_of\nmkdir -p", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
