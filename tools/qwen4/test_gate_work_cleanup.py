#!/usr/bin/env python3
"""tools/qwen4/test_gate_work_cleanup.py - PLAN-gate-tmp-cleanup's CPU tests, on a FAKE SERVER (a fake
serve/server.py: it saves a conversation into the config's --session-dir, writes the config's log, prints a
load failure to its stdout and exits - so every step below ends FAIL fast, which is exactly the case item 1
must clean: the sessions/ go at the step's end, PASS or FAIL):

  1. the four gate tools (served_smoke, vision_smoke, long_answer_check, long_ctx_check) delete their work
     folder's sessions/ at the step's end and keep server.log / server.out for evidence - drop_sessions is
     unit-tested (the folder with its nested saves goes, the logs stay) and pinned in each tool's finally,
     and each tool's main() is run against the fake server to prove the wiring end to end;
  2. the work folder defaults to a disk path under the install's var/gate (release_gate.GATE_WORK_SUBDIR),
     never tmpfs /tmp - default_work is tested per tool, and each run's FIRST printed line ("work ...") names
     the folder under var/gate (the plan: the path is said in the step's first line);
  3. release_gate's end-of-run report: work_leftovers_script names the var/gate folders and the older
     /tmp/qwen4-* ones and always exits 0 (bash -n checked), the win host's uses backslashes, work_leftovers
     prints the report (a failed read is a NOTE, never a verdict change), and run_host prints it at the end
     of every run (ssh_run mocked, as tools/test_release_gate.py mocks it).

CPU only: no engine, no GPU, and the real nvidia-smi is never run - a fake one (exit 1) shadows it on PATH,
so the tools' cards_held() query sees no card.  Nothing is written outside the temp folders under scratch/.

    cd <repo root> && /opt/llm/saguaro/.venv/bin/python -m unittest tools.qwen4.test_gate_work_cleanup -v
"""
from __future__ import annotations

import contextlib
import inspect
import io
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tools" / "qwen4")]
import release_gate as RG                       # noqa: E402  (the end-of-run report and the var/gate constant)
import long_answer_check as LA                  # noqa: E402
import long_ctx_check as LC                     # noqa: E402
import served_smoke as SS                       # noqa: E402
import vision_smoke as VS                       # noqa: E402

TOOLS = (SS, VS, LA, LC)   # the four gate tools whose steps leave a work folder with sessions/ in it
# The fake server: a stand-in serve/server.py that does what the real one does to the step's folders - it
# saves a conversation into the config's --session-dir (the saves that filled mangonel's /tmp), writes the
# config's log (the engine's stderr), prints a load failure to its stdout (the server's output) and exits -
# so every step ends FAIL fast and the end-of-step cleanup is what the test sees.
FAKE_SERVER = """\
import json, pathlib, sys
args = sys.argv[1:]
cfg = json.loads(pathlib.Path(args[args.index("--config") + 1]).read_text())
log = pathlib.Path(cfg["log"])
log.parent.mkdir(parents=True, exist_ok=True)
eng = cfg.get("args") or []
if "--session-dir" in eng[:-1]:
    sd = pathlib.Path(eng[eng.index("--session-dir") + 1])
    sd.mkdir(parents=True, exist_ok=True)
    (sd / "session-0001").write_text("a saved conversation\\n" * 64)
log.write_text("the fake engine started\\n")
print("the model failed to load: too little free VRAM", flush=True)
sys.exit(3)
"""


def fake_nvidia_smi() -> contextlib.AbstractContextManager:
    """A fake nvidia-smi (exit 1: no card) at the front of PATH - the tools' cards_held() query must never
    reach the real one (the cards serve other work; this test is CPU only)."""
    d = pathlib.Path(tempfile.mkdtemp(prefix="gate-work-cleanup-bin-", dir="scratch"))
    exe = d / "nvidia-smi"
    exe.write_text("#!/bin/sh\nexit 1\n")
    exe.chmod(0o755)
    old = os.environ.get("PATH", "")

    @contextlib.contextmanager
    def shadow():
        os.environ["PATH"] = f"{d}{os.pathsep}{old}"
        try:
            yield
        finally:
            os.environ["PATH"] = old
            shutil.rmtree(d, ignore_errors=True)

    return shadow()


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def run_tool(mod, root: pathlib.Path, extra=()) -> tuple:
    """One of the tools' main() against the fake server: a fake install root (serve/server.py = the fake),
    a config with --session-dir and --max-context (the shapes the tools require before they start the
    server), the real nvidia-smi shadowed.  Returns (exit code, the tool's output)."""
    (root / "serve").mkdir(parents=True, exist_ok=True)
    (root / "serve" / "server.py").write_text(FAKE_SERVER)
    cfg_path = root / "gate-work-test-config.json"
    cfg_path.write_text(json.dumps({"port": free_port(), "log": str(root / "unused.log"), "parallel": 1,
                                    "args": ["--pack", "/nonexistent.gguf", "--max-context", "8192",
                                             "--session-dir", str(root / "prod-sessions")]}))
    argv = ["tool", "--config", str(cfg_path), "--root", str(root), "--python", sys.executable,
            "--port", str(free_port()), *extra]
    old_argv, old = sys.argv, io.StringIO()
    sys.argv = argv
    try:
        with contextlib.redirect_stdout(old), fake_nvidia_smi():
            rc = mod.main()
    finally:
        sys.argv = old_argv
    return rc, old.getvalue()


class TestDefaultWork(unittest.TestCase):
    """Item 2: the work folder defaults to a disk path under the install's var/gate, never tmpfs /tmp."""

    def test_default_work_is_under_var_gate_and_unique(self):
        self.assertEqual(RG.GATE_WORK_SUBDIR, "var/gate")
        for mod in TOOLS:
            with tempfile.TemporaryDirectory(dir="scratch") as t, self.subTest(tool=mod.__name__):
                root = pathlib.Path(t)
                w1, w2 = mod.default_work(root), mod.default_work(root)
                self.assertEqual(w1.parent, root / "var" / "gate")
                self.assertTrue(w1.name.startswith(mod.WORK_PREFIX), w1.name)
                self.assertNotEqual(w1, w2)
                self.assertTrue(w1.is_dir())
                self.assertFalse(str(w1).startswith("/tmp"), str(w1))

    def test_the_step_says_the_path_in_its_first_line(self):
        """The plan's rule: the work folder's path is the step's first printed line ("work ...") - each
        tool's main prints it before anything else (pinned here on the source: the first print is the work
        line, so the gate log's first line of a step names where its sessions land)."""
        for mod in TOOLS:
            with self.subTest(tool=mod.__name__):
                src = inspect.getsource(mod.main)
                first_print = src.index("print(f\"work ")
                self.assertLess(first_print, src.index("subprocess.Popen"),
                                "the work line must print before the server starts")


class TestDropSessions(unittest.TestCase):
    """Item 1: the step's saved conversations go at its end; the logs stay for evidence."""

    def test_sessions_go_and_the_logs_stay(self):
        for mod in TOOLS:
            with tempfile.TemporaryDirectory(dir="scratch") as t, self.subTest(tool=mod.__name__):
                work = pathlib.Path(t)
                sess = work / "sessions" / "deep"
                sess.mkdir(parents=True)
                (sess / "session-0001").write_text("a saved conversation")
                (work / "server.log").write_text("engine lines")
                (work / "server.out").write_text("server lines")
                mod.drop_sessions(work)
                self.assertFalse((work / "sessions").exists(), mod.__name__)
                self.assertEqual((work / "server.log").read_text(), "engine lines")
                self.assertEqual((work / "server.out").read_text(), "server lines")

    def test_no_sessions_folder_is_not_an_error(self):
        for mod in TOOLS:
            with tempfile.TemporaryDirectory(dir="scratch") as t, self.subTest(tool=mod.__name__):
                mod.drop_sessions(pathlib.Path(t))   # (a dry run or a FAIL config leaves no sessions/)

    def test_each_tool_calls_drop_sessions_in_its_finally(self):
        """PASS or FAIL: the call sits in the tool's finally, so it runs however the step ends."""
        for mod in TOOLS:
            with self.subTest(tool=mod.__name__):
                src = inspect.getsource(mod.main)
                self.assertIn("drop_sessions(work)", src[src.rindex("finally:"):], mod.__name__)


class TestStepEndCleansSessions(unittest.TestCase):
    """Items 1 + 2 end to end on the fake server: every tool's step ends (here: FAIL - the fake server
    exits), and after it the work folder is under the install's var/gate (its path in the step's first
    line), its sessions/ is gone, and server.log / server.out stay for evidence."""

    def check(self, mod, extra=()):
        with tempfile.TemporaryDirectory(dir="scratch") as t:
            root = pathlib.Path(t)
            rc, out = run_tool(mod, root, extra)
            self.assertEqual(rc, 1, out)   # (the fake server fails the step: the cleanup must run anyway)
            lines = out.splitlines()
            self.assertTrue(lines and lines[0].startswith("work "), out)
            work = pathlib.Path(lines[0].split(" ", 1)[1])
            self.assertEqual(work.parent, root / "var" / "gate", mod.__name__)
            self.assertTrue(work.name.startswith(mod.WORK_PREFIX), work.name)
            self.assertFalse((work / "sessions").exists(),
                             f"{mod.__name__}: the step left its sessions/ behind")
            self.assertTrue((work / "server.log").exists(), "server.log must stay for evidence")
            self.assertTrue((work / "server.out").exists(), "server.out must stay for evidence")

    def test_served_smoke(self):
        self.check(SS)

    def test_vision_smoke(self):
        self.check(VS)

    def test_long_answer_check(self):
        self.check(LA)

    def test_long_ctx_check(self):
        self.check(LC)


class TestWorkLeftovers(unittest.TestCase):
    """Item 3: release_gate prints the work folders the run left and their size at the end."""

    def test_the_script_names_both_folders_and_always_exits_0(self):
        s = RG.work_leftovers_script("mangonel", "/opt/llm/saguaro-beta")
        self.assertIn('BETA=/opt/llm/saguaro-beta', s)
        self.assertIn('"$BETA/var/gate"/qwen4-*/', s)
        self.assertIn('/tmp/qwen4-*/', s)   # (the 12-16 gate's leftovers in mangonel's tmpfs /tmp)
        self.assertIn('du -sk', s)          # (the size)
        self.assertIn('exit 0', s)          # (best effort: never the run's verdict)
        p = subprocess.run(["bash", "-n"], input=s, text=True, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_the_win_script_uses_backslashes(self):
        s = RG.work_leftovers_script("win", r"C:\llm\saguaro-beta")
        self.assertIn(r"$BETA\var\gate", s)
        self.assertIn("qwen4-*", s)

    def test_work_leftovers_prints_the_report(self):
        calls = []
        orig = RG.ssh_run
        RG.ssh_run = lambda host, script: (calls.append((host, script)) or (0, "the work folders the gate left:\n  63 KiB  /x/var/gate/qwen4-longctx-a"))
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                RG.work_leftovers("mangonel", argparse_beta("/opt/llm/saguaro-beta"))
            self.assertIn("63 KiB", out.getvalue())
            self.assertEqual(calls[0][0], "mangonel")
        finally:
            RG.ssh_run = orig

    def test_a_failed_read_is_a_note_never_a_verdict(self):
        orig = RG.ssh_run
        RG.ssh_run = lambda host, script: (1, "ssh: boom")
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                RG.work_leftovers("mangonel", argparse_beta("/opt/llm/saguaro-beta"))
            self.assertIn("NOTE", out.getvalue())
        finally:
            RG.ssh_run = orig

    def test_run_host_reports_at_the_end(self):
        """The report runs at the end of every run_host - PASS or FAIL (the wrapper around _run_steps;
        ssh_run mocked as tools/test_release_gate.py mocks it)."""
        reported = []
        orig, orig_wl = RG.ssh_run, RG.work_leftovers
        RG.ssh_run = lambda host, script: (0, "")
        RG.work_leftovers = lambda host, a: reported.append(host)
        try:
            with tempfile.TemporaryDirectory(dir="scratch") as t:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    rc = RG.run_host("mangonel", "v1.3.0-rc8", knobs(), pathlib.Path(t) / "gate.jsonl")
                self.assertEqual(rc, 0)
                self.assertEqual(reported, ["mangonel"])
        finally:
            RG.ssh_run, RG.work_leftovers = orig, orig_wl


def argparse_beta(beta: str):
    import argparse
    return argparse.Namespace(beta=beta)


def knobs(**kw):
    """The run's knobs the steps read (the shape tools/test_release_gate.py's knobs() gives)."""
    import argparse
    d = dict(beta="/opt/llm/saguaro-beta", gguf=None, exe=None, port=8091, gpu="0", mtp="3", split_gpus=0,
             engine_args="", ctx=16384, config=None, load=False, steady_s=120, saves_items="disk",
             start_timeout=600, metrics_url=None, prod_key="", cuda_arch="86", long_tokens=6000,
             soak=False, no_soak=False, soak_min=20, longctx_tokens=200000, longctx_timeout=3600)
    d.update(kw)
    return argparse.Namespace(**d)


if __name__ == "__main__":
    unittest.main()