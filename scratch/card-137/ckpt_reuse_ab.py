#!/usr/bin/env python3
"""scratch/card-137/ckpt_reuse_ab.py - the SAGUARO_CKPT_LIVE_REUSE card A/B (PLAN-card-prep-137 step 2): the
12-conversation x 3-turn save run, policies delay120 vs delay120reuse, in scratch/save-tuning/card_run.py's
shape (recovered from this repo's git history at 66fc16b780 - the file is not in this worktree; the shape, the
two figures and the log counts are that tool's, and agent_replay.py is carried here unchanged beside this
file).

Per policy: a fresh test copy of the run config (cardrun: its own log and session folder under out/<policy>,
the sessions folder wiped per policy - a re-run starts with no saved conversations, the house rule), the
policy's env folded into the test config's "env" (the server merges it into the engine's environment - no
os.environ leakage between policies in one process), the agent-like replay (agent_replay.py: 12 conversations
at once, one thread each, 3 turns, a uniform 3-120 s pause drawn from the seed alone so every policy sees
identical traffic), and then the plan's figures:

  * writes: the process tree's /proc/<pid>/io write_bytes (a FLOOR - the kernel's writeback of dirty pages
    lands on flusher threads and is not attributed to the writer) cross-checked against the session folder's
    own byte growth (exact, on disk);
  * time-to-first-token on returns: the replay's return_ttft (the conversations coming back after their
    pause - the figure a dropped save costs, the conversation's file behind and the restore re-reading);
  * the engine's own counts from the two logs: turn saves landed ("after its turn"), dropped ("dropped the
    turn save" / ") dropped:"), and the sess_event=ckpt_use lines ("restore used") - the reuse the switch adds.

The arms interleave A/B/A/B with the policy order rotated per rep (--reps), so a warming box cannot favour a
policy; per policy the reps aggregate into one row.  One build carries both policies (SAGUARO_TEST_EXE / the
env's - cardrun's rule: every row prints the exe it started).

    SAGUARO_TEST_EXE=<candidate build> python3 scratch/card-137/ckpt_reuse_ab.py --config CONFIG.json \
        --port 8092 [--reps 2] [--policies delay120 delay120reuse]

Exit: 0 every policy ran clean, 1 a policy errored or a gate below failed, 2 a bad shape."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "card_tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cardrun        # noqa: E402
import agent_replay   # noqa: E402  (carried unchanged from 66fc16b780's scratch/save-tuning/)

# the plan's two policies, plus today's for reference (--policies overrides the list).  Every switch is off
# unless set, so "today" adds nothing; delay120reuse is the step-2 delay + SAGUARO_CKPT_LIVE_REUSE.
POLICIES = {
    "today": {},
    "delay120": {"SAGUARO_TURN_SAVE_DELAY_S": "120"},
    "delay120reuse": {"SAGUARO_TURN_SAVE_DELAY_S": "120", "SAGUARO_CKPT_LIVE_REUSE": "1"},
}


def tree_pids(root: int) -> list:
    """The process tree rooted at `root` (card_run.py's): every pid whose ppid chain reaches it, from
    /proc/<pid>/stat (the comm field can hold spaces and parens: the fields after the last ')' are state,
    ppid, ...)."""
    ppid: dict = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat", "rb") as f:
                stat = f.read()
            fields = stat[stat.rindex(b")") + 2:].split()
            ppid[int(d)] = int(fields[1])
        except (OSError, ValueError, IndexError):
            continue
    kids: dict = {}
    for pid, pp in ppid.items():
        kids.setdefault(pp, []).append(pid)
    tree, stack = [], [root]
    while stack:
        p = stack.pop()
        tree.append(p)
        stack.extend(kids.get(p, []))
    return tree


def tree_write_bytes(root: int) -> tuple:
    """(sum of write_bytes over the tree, the pids whose /proc/<pid>/io was readable) - a FLOOR (card_run.py's
    note: the kernel's writeback is not attributed to the writer)."""
    total, readable = 0, []
    for p in tree_pids(root):
        try:
            with open(f"/proc/{p}/io") as f:
                for ln in f:
                    if ln.startswith("write_bytes:"):
                        total += int(ln.split()[1])
                        readable.append(p)
                        break
        except (OSError, ValueError):
            continue
    return total, readable


def folder_bytes(path: Path) -> int:
    """The session folder's bytes on disk now (the exact written figure: what the policy left behind)."""
    total = 0
    try:
        for p in Path(path).rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                continue
    except OSError:
        return 0
    return total


def count_events(serve_log: str, engine_log: str) -> dict:
    """The engine's own session counts from the two logs (card_run.py's)."""
    return {
        "turn_saved": serve_log.count("after its turn ("),
        "turn_dropped": serve_log.count("dropped the turn save") + engine_log.count(") dropped:"),
        "ckpt_use": serve_log.count("restore used "),
    }


def run_policy(name: str, rep: int, cfg_path: Path, port: int, base: Path, replay: dict, python: str) -> dict:
    out = base / name / f"rep{rep}"
    if out.is_dir():
        shutil.rmtree(out)                      # a re-run starts with no saved conversations, as the house rule says
    out.mkdir(parents=True)
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    fam = cardrun.family_of(cfg)
    if fam != "qfn":
        print(f"  note: {name}: the config is a {fam} engine - the save switches are the Qwen engines' "
              f"(the row measures the config as it stands)", flush=True)
    try:
        cardrun.ensure_slot_dir(cfg, out)       # the config gains --session-dir out/sessions when it has none
    except ValueError as e:
        print(f"  note: {name}: {e}", flush=True)
    ensured = out / "config_ensured.json"
    ensured.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    tc_path, tc, exe = cardrun.write_test_config(ensured, out, port)
    env = dict(tc.get("env") or {})
    env.update(POLICIES[name])
    tc["env"] = env
    tc_path.write_text(json.dumps(tc, indent=1), encoding="utf-8")

    srv = cardrun.CardServer(tc_path, port, out, python=python)
    row = {"policy": name, "rep": rep, "env": POLICIES[name], "exe": exe}
    print(f"[{name} rep{rep}] starting the test copy on :{port} (exe {exe})...", flush=True)
    srv.start()
    try:
        srv.wait_ready()
        io0, _ = tree_write_bytes(srv.proc.pid)
        fol0 = folder_bytes(out / "sessions")
        t0 = time.monotonic()
        rep_res = agent_replay.run_replay(port, on_request=lambda r: print(
            f"  [{name}] conv {r['conv']:2d} turn {r['turn']}: ttft {r['ttft_s']:.2f} s"
            + (f"  ERR {r['err']}" if r["err"] else ""), flush=True), **replay)
        wall = time.monotonic() - t0
        io1, pids = tree_write_bytes(srv.proc.pid)
        fol1 = folder_bytes(out / "sessions")
        ev = count_events(srv.read_serve_log(), srv.read_engine_log())
        row.update({"wall_s": round(wall, 1), "write_bytes_mib": round((io1 - io0) / (1 << 20), 1),
                    "io_pids": len(pids), "folder_mib": round((fol1 - fol0) / (1 << 20), 1),
                    "turn_saved": ev["turn_saved"], "turn_dropped": ev["turn_dropped"],
                    "ckpt_use": ev["ckpt_use"], "errors": rep_res["errors"],
                    "first_ttft": rep_res["first_ttft"], "return_ttft": rep_res["return_ttft"]})
        (out / "replay.json").write_text(json.dumps(rep_res, indent=1), encoding="utf-8")
    finally:
        srv.stop()
    return row


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="scratch/card-137/ckpt_reuse_ab.py",
                                 description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True, help="the run config JSON (read-only; a test copy per policy per rep)")
    ap.add_argument("--port", type=int, default=8092, help="the test copies' port (one at a time)")
    ap.add_argument("--out", default="scratch/card-137/out-ckpt", help="the run's folder (per-policy subfolders)")
    ap.add_argument("--policies", nargs="+", default=["delay120", "delay120reuse"],
                    help="the policies to run (default: the plan's two; 'today' is available for reference)")
    ap.add_argument("--reps", type=int, default=1, help="repetitions per policy (the policy order rotates per rep)")
    ap.add_argument("--python", default=os.environ.get("PYTHON") or sys.executable,
                    help="the interpreter that runs serve.server (the box's venv)")
    for opt, kw in (("--convs", dict(type=int, default=12)), ("--turns", dict(type=int, default=3)),
                    ("--pause-min", dict(type=float, default=3.0)), ("--pause-max", dict(type=float, default=120.0)),
                    ("--seed", dict(type=int, default=7)), ("--max-tokens", dict(type=int, default=256)),
                    ("--tokens", dict(type=int, default=1500))):
        ap.add_argument(opt, **kw)
    a = ap.parse_args(argv[1:])
    if not Path(a.config).is_file():
        print(f"no such config: {a.config}", file=sys.stderr)
        return 2
    unknown = [n for n in a.policies if n not in POLICIES]
    if unknown:
        print(f"unknown polic{'y' if len(unknown) == 1 else 'ies'}: {', '.join(unknown)}; known: "
              f"{', '.join(POLICIES)}", file=sys.stderr)
        return 2
    if not os.environ.get("SAGUARO_TEST_EXE"):
        print("note: SAGUARO_TEST_EXE is not set - the config's own exe runs (cardrun's rule: a row cannot be "
              "read as the candidate's unless the exe it started is named)", file=sys.stderr)
    base = Path(a.out)
    base.mkdir(parents=True, exist_ok=True)
    replay = dict(convs=a.convs, turns=a.turns, pause_min=a.pause_min, pause_max=a.pause_max, seed=a.seed,
                  max_tokens=a.max_tokens, tokens=a.tokens)
    rows = []
    for rep in range(a.reps):
        order = a.policies[rep % len(a.policies):] + a.policies[:rep % len(a.policies)]  # rotate: a warming box
        for name in order:                                                              # cannot favour a policy
            try:
                rows.append(run_policy(name, rep, Path(a.config), a.port, base, replay, a.python))
            except Exception as e:                 # one policy failing does not end the run (card_run.py's rule)
                print(f"[{name} rep{rep}] FAILED: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                rows.append({"policy": name, "rep": rep, "error": f"{type(e).__name__}: {e}"})
    # aggregate the reps per policy
    agg = {}
    for r in rows:
        agg.setdefault(r["policy"], []).append(r)
    print()
    print(f"{'policy':<14} {'reps':>4} {'write MiB':>10} {'folder MiB':>10} {'saved':>6} {'dropped':>8} "
          f"{'ckpt_use':>8} {'TTFT ret p50':>12} {'p95':>7} {'max':>7} {'wall s':>7}")
    for name in a.policies:
        rs = [r for r in agg.get(name, []) if "error" not in r]
        if not rs:
            errs = [r for r in agg.get(name, []) if "error" in r]
            print(f"{name:<14} {'FAILED':>4}  {(errs[0]['error'][:70] if errs else 'no run')}")
            continue
        w = sum(r["write_bytes_mib"] for r in rs) / len(rs)
        f = sum(r["folder_mib"] for r in rs) / len(rs)
        s = sum(r["turn_saved"] for r in rs)
        d = sum(r["turn_dropped"] for r in rs)
        u = sum(r["ckpt_use"] for r in rs)
        p50 = sum(r["return_ttft"]["p50"] for r in rs) / len(rs)
        p95 = sum(r["return_ttft"]["p95"] for r in rs) / len(rs)
        mx = max(r["return_ttft"]["max"] for r in rs)
        wl = sum(r["wall_s"] for r in rs) / len(rs)
        print(f"{name:<14} {len(rs):>4} {w:>10.1f} {f:>10.1f} {s:>6} {d:>8} {u:>8} {p50:>12.2f} {p95:>7.2f} "
              f"{mx:>7.2f} {wl:>7.0f}")
    print("write MiB: the tree's /proc/<pid>/io write_bytes (a floor - the kernel's writeback is not attributed "
          "to the writer); folder MiB: the session folder's growth (exact); TTFT: the returning turns' "
          "time-to-first-token (the figure a dropped save costs).  The reuse's own figure: ckpt_use > 0 on the "
          "delay120reuse arm and the writes no higher than delay120's for the same traffic.")
    (base / "table.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"wrote {base / 'table.json'}")
    return 1 if any("error" in r for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))