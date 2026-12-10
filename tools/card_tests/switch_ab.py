#!/usr/bin/env python3
"""tools/card_tests/switch_ab.py - the 1.3.6 card plan's switch A/B runner (docs/design/CARDPLAN-1.3.6.md).

One load, one arm pair, the rc135 `run_switch_ab` pattern in git this time - for the 1.3.6 branches that are
NOT port branches (the port branches are `port_batch.py`'s, on saguaro/q1-port-card-batch).  The plan sizes a
speed claim at TWO loads - the off arm and the on arm, back to back in one window - so this runs the two arms
interleaved (`--reps`, default 1 = one off + one on; `--reps 2` is the confirmation pass) on ONE engine (the
switch is an env, one build serves both arms, as the port run.sh scripts and port_batch.py do), through
cardrun's test copy (own port, own log, own session dir, the config itself read-only).

    ./tools/card_tests/switch_ab.py <config> --port 8091 --load MG-1 --host t4 \\
        --off SAGUARO_BURST_WIDE=0 --on SAGUARO_BURST_WIDE=16 \\
        --need-line 'SAGUARO_BURST_WIDE' --exactness identity [--read8k F] [--dry-run]

The rules every load carries (the card plan's "rules" section, with their sources):

  * the explicit-off rule (p40_sweep's, the rc135 switch A/Bs'): `--off` names the off arm's value for EVERY
    switch explicitly (`SAGUARO_X=0`), never leaves it unset - "off" then means what the row says it means.
    `--off` is required and must be non-empty.  The arm's env is written into the TEST COPY's env block, which
    serve/server.py's child_env() overlays ON TOP of the process env (server.py:3574-3582), so the override
    wins over whatever the live config carries.
  * the on-arm log line (the rc135 review's H1): `--need-line TEXT` (repeatable) - the ON arm's engine log must
    carry each line; a switch that never took effect FAILS the load, it does not pose as a measured result.
    Checked on the ON arm only (checking the off arm's key cannot fail).
  * exactness (the plan's split): `--exactness identity` - the probes' greedy answer shas must match across
    every arm (p40_sweep's identity gate); a differ is DIFFERS and FAILS the load (red until explained).
    `--exactness kl` - the numerics move on purpose (a different rounding, a new kernel body); the shas are
    NOT the gate, `--kl-cmd` is printed per arm for the manager to run (the tool needs a card and the lead),
    and the load does not fail on a sha differ - the row says kl-owed.  `--exactness report` - measure only,
    no exactness gate (the sm_60-style "the KL is the gate that counts" shape).
  * the figures' source (port_batch's M3 lesson): the reply's `timings` - serve/server.py's request_timings(),
    built from the engine's parsed DONE and carried on the answer in llama.cpp's names (predicted_per_second /
    prompt_per_second) - first; the engine log's DONE line second; wall time last, said per probe.  The engine
    log NEVER carries a DONE line (the server spawns the engine with stdout=PIPE and consumes it in-process),
    so the timings are the figure that counts.
  * the card state (p40_sweep night 1's lesson): `--gpu-state-cmd CMD` samples the card's state before the
    server starts and after the probes (p40_gpu_state.py on the NVIDIA boxes, a rocm-smi shape on mortar);
    the run's record carries both, so the table compares same-state pairs only.  A delta measured across two
    clock states is not a result.
  * one PASS/FAIL line (cardrun.verdict's shape) + a row (the port-branch row format, so a load's row and a
    port's row read alike) + every run's figures in runs.jsonl under --out.  Speed is REPORTED, never decided
    (the rc135 A/B template's words): the load PASSES on a clean run + the on-arm line + the exactness gate;
    the POS/NEU/NEG verdict is the row's, for the manager's table.

Guards: own port (the production port and the config's own port are refused; an occupied port stops the run),
own dirs (everything written lives under --out, default scratch/switch-ab-<load>, and an --out inside a tree
that has a saguaro-*.json next to saguaro.py is refused unless --out-inside - the 189 GB lesson), the config
is only read, --kv-streaming must carry its value and --ctx is never shrunk under the prompt (cardrun's
rules), and NO GPU work happens here: the server, the engine and the probes are the manager's card box's.
--dry-run prints the plan and runs nothing (it writes no folder - the rc135's pre-dry mkdir lesson).

The pure helpers (delta_pct / grade / render_row / update_results / parse_done / probe_figures) mirror
tools/card_tests/port_batch.py's, which is not in this tree (it lands with saguaro/q1-port-card-batch, #103);
they are restated here so this tool is self-contained and the two print rows that read alike.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cardrun  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

HOSTS = ("t4", "amd", "p40", "mac")
PROD_PORTS = (5812,)                      # the production instance's port (port_batch's, the run.sh scripts')
DEFAULT_PORT = 5981

DECODE_PROMPT = "In one sentence, what does a KV cache do for a transformer's decode?"
CHAT_PROMPTS = {"chat1": "Name the three parts of a transformer layer, in order, one line each.",
                "chat2": "A user asks for a haiku about cold storage. Write it."}

ROW_HEAD = ("| load | host | engine | switches | verdict | decode tok/s off->on (delta) | chats |"
            " 8K read tok/s off->on | exactness | note |")
ROW_SEP = "|" + "-" * (len(ROW_HEAD) - 2) + "|"


# ---------------------------------------------------------------- the pure helpers (port_batch's, restated)

def delta_pct(off, on):
    if not off:
        return None
    return (on - off) / off * 100.0


def grade(dpct, exact, mode, band):
    """POS / NEU / NEG (or KL-OWED / DIFFERS / -) from the decode tok/s delta and the exactness gate.
    `exact` None = not measured; False on an identity load is DIFFERS (red until explained); False on a KL
    load is KL-OWED (the manager runs the KL gate; the speed figures stand either way)."""
    if dpct is None:
        return "-"
    if exact is False:
        return "KL-OWED" if mode == "kl" else "DIFFERS"
    if dpct >= band:
        return "POS"
    if dpct <= -band:
        return "NEG"
    return "NEU"


def render_row(load, host, engine, switches, verdict, decode, chats, read, exact, note):
    return ("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (load, host, engine, switches or "-", verdict, decode, chats, read, exact, note or "-"))


def update_results(path, rows):
    """The matrix update (port_batch's): a row keyed "| <load> | <host> |" in the file is replaced, a missing
    one appended; the file is created with the header when absent, and an existing file that carries no header
    row gets the header seeded on top - a bare row with no ROW_HEAD above it is not a readable matrix."""
    path = Path(path)
    if path.is_file():
        lines = path.read_text(encoding="utf-8").splitlines()
    else:
        lines = []
    if not any(ln.lstrip().startswith("| load | host |") for ln in lines):
        lines = [ROW_HEAD, ROW_SEP] + lines
    for row in rows:
        cells = [c.strip() for c in row.split("|")]
        load, host = cells[1], cells[2]
        hit = [i for i, ln in enumerate(lines)
               if ln.strip().startswith("|") and len(ln.split("|")) > 2
               and ln.split("|")[1].strip() == load and ln.split("|")[2].strip() == host]
        if hit:
            lines[hit[0]] = row
        else:
            lines.append(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rows


def parse_done(log_text):
    """The engine's last DONE line in this run's log text: (made, prompt_tokens, prompt_ms, decode_ms,
    finish).  None when the log carries none (the figures then fall to the next source, probe_figures)."""
    last = None
    for ln in log_text.splitlines():
        m = re.match(r"DONE\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+(\S+)", ln.strip())
        if m:
            last = m
    if not last:
        return None
    return (int(last.group(1)), int(last.group(2)), float(last.group(3)), float(last.group(4)),
            last.group(5))


def probe_figures(name, reply, made, wall, done=None):
    """(decode_tps, src, read_tps) for one probe, best source first - port_batch's M3 fix: the reply's
    `timings` (the server's parsed engine DONE in llama.cpp's names) gives the exact rates; the engine log's
    DONE line is the fallback and wall time last, `src` says which.  read_tps is the read8k probe's only
    figure and stays None when neither source carries a prompt clock."""
    tim = (reply or {}).get("timings") or {}
    read_tps = None
    if name == "read8k":
        rps = tim.get("prompt_per_second") or (
            tim["prompt_n"] / (tim["prompt_ms"] / 1000.0)
            if tim.get("prompt_ms") and tim.get("prompt_n") else None)
        if rps:
            read_tps = round(rps, 1)
    tps = tim.get("predicted_per_second") or (
        tim["predicted_n"] / (tim["predicted_ms"] / 1000.0)
        if tim.get("predicted_ms") and tim.get("predicted_n") else None)
    if tps:
        return round(float(tps), 2), "timings", read_tps
    if done and done[0] > 1 and done[3] > 0:
        if read_tps is None and name == "read8k" and done[1] > 0 and done[2] > 0:
            read_tps = round(done[1] / (done[2] / 1000.0), 1)
        return round((done[0] - 1) / (done[3] / 1000.0), 2), "done", read_tps
    if made > 0 and wall > 0:
        return round(made / wall, 2), "wall", None
    return None, None, read_tps


def summarize_arm(res):
    """One arm's figures across its probes: the mean decode tok/s, the probes' shas (the exactness
    fingerprint), the 8K read's tok/s, the need-lines the engine log carried."""
    probes = res.get("probes") or {}
    decode = probes.get("decode") or {}
    shas = {k: v.get("sha") for k, v in probes.items()}
    read = probes.get("read8k") or {}
    return {"decode_tps": decode.get("tps"), "src": decode.get("src"), "shas": shas,
            "read_tps": read.get("read_tps"), "need_lines": res.get("need_lines") or []}


def parse_env_spec(specs, what):
    """["VAR=VAL", ...] -> {VAR: VAL}.  A spec without '=' is refused by name (the explicit-off rule wants a
    value, not a bare name)."""
    out = {}
    for s in specs or []:
        name, sep, val = s.partition("=")
        name = name.strip()
        if not sep or not name:
            raise SystemExit(f"--{what} {s!r}: wants VAR=VAL (the {what} arm names its values explicitly)")
        out[name] = val
    return out


# ---------------------------------------------------------------- the run

def port_guard(args, cfg):
    """The production-port refusal and the config's own port (port_batch's / the run.sh scripts' rule)."""
    if args.port in PROD_PORTS:
        raise SystemExit(f"port {args.port} is a production port - the load runs its own (never the install's)")
    cfg_port = int(cfg.get("port") or 0)
    if cfg_port and args.port == cfg_port:
        raise SystemExit(f"port {args.port} is the config's own production port - pick another (--port)")


def out_guard(out: Path, out_inside: bool):
    """An --out inside a tree that has a saguaro-*.json next to saguaro.py is refused (a sweep run from an
    install wrote 189 GB into it on 12-02) unless --out-inside."""
    out = Path(out).resolve()
    if not out_inside and (out / "saguaro.py").exists() and list(out.glob("saguaro-*.json")):
        raise SystemExit(f"--out {out} is an install tree (saguaro.py + a saguaro-*.json beside it) - the run's "
                         f"folder must be elsewhere, or pass --out-inside if you mean it")
    return out


def write_arm_config(live_cfg: dict, arm_env: dict, aout: Path) -> Path:
    """The arm's source config: a copy of the live config with the arm's env overlaid (child_env overlays the
    config's env ON TOP of the process env, so the overlay is what reaches the engine), written under the
    arm's folder for cardrun.write_test_config to turn into the test copy."""
    c = json.loads(json.dumps(live_cfg))
    env = dict(c.get("env") or {})
    env.update(arm_env)
    c["env"] = env
    aout.mkdir(parents=True, exist_ok=True)
    p = aout / "config-src.json"
    p.write_text(json.dumps(c, indent=1), encoding="utf-8")
    return p


def gpu_state(cmd):
    """The card's state from --gpu-state-cmd, '' when no command is given (the run says so), or the command's
    failure said (a state that could not be read is recorded as such, not guessed)."""
    if not cmd:
        return ""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        return (r.stdout or r.stderr or "").strip()
    except (OSError, subprocess.SubprocessError) as e:
        return f"<state command failed: {e}>"


def measure_arm(cfg_path, aout, port, exe, probes, python, need_lines, state_cmd):
    """One arm's measurement: the test server up (own port, own dirs - the caller has set the arm's env into
    the config copy), the probes through it greedy, the figures from the reply's `timings` (the server's
    parsed engine DONE in llama.cpp's names), the log's DONE line and wall time as the said fallbacks, the
    on-arm need-lines read from the engine log, the card state sampled around the run."""
    if exe:
        os.environ["SAGUARO_TEST_EXE"] = str(exe)
    state_before = gpu_state(state_cmd)
    tc_path, _tc, used = cardrun.write_test_config(cfg_path, aout, port)
    srv = cardrun.CardServer(tc_path, port, aout, python=python)
    res = {"exe": used, "state_before": state_before, "probes": {}}
    try:
        srv.start()
        srv.wait_ready()
        model = cardrun.model_id(port)
        for name, messages, max_new in probes:
            mark = cardrun.log_mark(srv.engine_log)
            t0 = time.time()
            body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_new}
            reply = cardrun.ask(port, body)
            wall = time.time() - t0
            text, finish, _cached = cardrun.answer_of(reply)
            usage = reply.get("usage") or {}
            made = int(usage.get("completion_tokens") or 0)
            done = parse_done(cardrun.read_log(srv.engine_log, mark))
            tps, src, read_tps = probe_figures(name, reply, made, wall, done)
            entry = {"sha": hashlib.sha256(text.encode()).hexdigest()[:16], "tokens": made,
                     "finish": finish, "wall_s": round(wall, 1)}
            if tps is not None:
                entry["tps"], entry["src"] = tps, src
            if read_tps is not None:
                entry["read_tps"] = read_tps
            res["probes"][name] = entry
        log = srv.read_engine_log()   # this run's engine log, from the mark start() took
        res["need_lines"] = [ln for ln in (need_lines or []) if ln and ln in log]
        res["need_lines_missing"] = [ln for ln in (need_lines or []) if ln and ln not in log]
    finally:
        srv.stop()
        res["state_after"] = gpu_state(state_cmd)
    return res


def load_figures(results):
    """One load's off/on figures over its interleaved arms: the mean decode tok/s per arm, the exactness
    fingerprint (the probes' shas must agree across every arm of the load), the 8K read means."""
    offs, ons, off_reads, on_reads = [], [], [], []
    fingerprints = []
    for a in results.get("arms", []):
        fig = summarize_arm(a)
        (offs if a["arm"] == "off" else ons).append(fig["decode_tps"])
        (off_reads if a["arm"] == "off" else on_reads).append(fig["read_tps"])
        fingerprints.append(fig["shas"])
    if not offs or not ons:
        return None

    def mean(xs):
        vals = [x for x in xs if x]
        return round(sum(vals) / len(vals), 2) if vals else None

    off_tps, on_tps = mean(offs), mean(ons)
    exact = None
    if fingerprints:
        first = fingerprints[0]
        exact = all(fp == first for fp in fingerprints)
    return {"off_tps": off_tps, "on_tps": on_tps, "delta": delta_pct(off_tps, on_tps),
            "exact": exact, "off_read": mean(off_reads) or None, "on_read": mean(on_reads) or None,
            "src": next((summarize_arm(a)["src"] for a in results["arms"] if summarize_arm(a)["src"]), "")}


def load_row(load, host, family, fig, switches, band, mode, note_extra=""):
    """One load's finished row: the figures in, POS/NEU/NEG (or KL-OWED / DIFFERS) out."""
    if fig is None:
        return render_row(load, host, family, switches, "-", "-", "-", "-", mode, note_extra or "not measured")
    chats = "same" if fig["exact"] else ("differ" if fig["exact"] is False else "?")
    exact = {"identity": "same" if fig["exact"] else "DIFFERS",
             "kl": "kl-owed" if fig["exact"] is False else ("same" if fig["exact"] else "?"),
             "report": "-"}[mode]
    v = grade(fig["delta"], fig["exact"], mode, band)
    decode = ("-" if fig["off_tps"] is None or fig["on_tps"] is None
              else f"{fig['off_tps']}->{fig['on_tps']} ({fig['delta']:+.1f}%)")
    read = ("-" if fig["off_read"] is None and fig["on_read"] is None
            else f"{fig['off_read']}->{fig['on_read']}")
    note = (fig.get("src") or "") + (("; " + note_extra) if note_extra else "")
    return render_row(load, host, family, switches, v, decode, chats, read, exact, note)


def owed_assets(args):
    """What a real run is owed before it can measure (port_batch's shape)."""
    owed = []
    if not args.read8k:
        owed.append("--read8k FILE (an ~8K-token prompt; the read arm is owed without it)")
    if not args.exe and not os.environ.get("SAGUARO_TEST_EXE"):
        owed.append("--exe / SAGUARO_TEST_EXE (the 1.3.6 test build; without it both arms run the config's own "
                    "exe - the install's engine - which is only the candidate if the install IS the build)")
    return owed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", help="the run config JSON (the one the live server uses; it is only read)")
    ap.add_argument("--port", type=int, required=True, help="the port to run the test copy on")
    ap.add_argument("--load", required=True, help="the card plan's load id (the row's key, e.g. MG-1)")
    ap.add_argument("--host", required=True, choices=HOSTS, help="the host class (the row's key)")
    ap.add_argument("--off", action="append", required=True, metavar="VAR=VAL",
                    help="the OFF arm's explicit env (repeatable; the explicit-off rule - never unset)")
    ap.add_argument("--on", action="append", required=True, metavar="VAR=VAL",
                    help="the ON arm's env (repeatable)")
    ap.add_argument("--need-line", action="append", default=[], metavar="TEXT",
                    help="a line the ON arm's engine log must carry (repeatable; the rc135 H1 gate)")
    ap.add_argument("--exactness", choices=("identity", "kl", "report"), default="identity",
                    help="identity: the greedy shas must match (a differ FAILS); kl: the shas are not the gate, "
                         "--kl-cmd is printed for the manager; report: measure only (default identity)")
    ap.add_argument("--kl-cmd", help="the KL command to print per arm for --exactness kl (the manager runs it)")
    ap.add_argument("--reps", type=int, default=1,
                    help="off/on interleavings (default 1 = the two loads a speed claim needs; 2 confirms)")
    ap.add_argument("--speed-band", type=float, default=2.0, help="the NEU band, percent (default 2.0)")
    ap.add_argument("--decode-max", type=int, default=128, help="the decode probe's max_tokens (default 128)")
    ap.add_argument("--chat1", help="chat 1's prompt file (default the built-in)")
    ap.add_argument("--chat2", help="chat 2's prompt file (default the built-in)")
    ap.add_argument("--read8k", help="the 8K-read prompt file (an ~8K-token prompt; owed for a real run)")
    ap.add_argument("--exe", help="the 1.3.6 test build: a binary path or a build folder (else SAGUARO_TEST_EXE, "
                                  "else the config's own exe - printed loudly)")
    ap.add_argument("--gpu-state-cmd", help="a command printing the card's state, sampled around each run "
                                            "(p40_gpu_state.py on NVIDIA, a rocm-smi shape on mortar)")
    ap.add_argument("--out", default=None, help="the run's folder (default scratch/switch-ab-<load>)")
    ap.add_argument("--out-inside", action="store_true", help="allow --out inside an install tree")
    ap.add_argument("--results", help="a results matrix to update (rows also print to stdout)")
    ap.add_argument("--python", help="the python for the server (default: this one)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan; run nothing, write nothing")
    args = ap.parse_args(argv)

    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        raise SystemExit(f"no such config: {cfg_path}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    family = cardrun.family_of(cfg)
    off_env = parse_env_spec(args.off, "off")
    on_env = parse_env_spec(args.on, "on")
    if not off_env:
        raise SystemExit("--off is required and must name a value (the explicit-off rule)")
    if args.exactness == "kl" and not args.kl_cmd:
        print("NOTE: --exactness kl with no --kl-cmd - the KL gate is owed and the row will say kl-owed", flush=True)
    out = out_guard(Path(args.out) if args.out else Path("scratch") / f"switch-ab-{args.load}", args.out_inside)

    chat1 = Path(args.chat1).read_text() if args.chat1 else CHAT_PROMPTS["chat1"]
    chat2 = Path(args.chat2).read_text() if args.chat2 else CHAT_PROMPTS["chat2"]
    probes = [("decode", [{"role": "user", "content": DECODE_PROMPT}], args.decode_max),
              ("chat1", [{"role": "user", "content": chat1}], args.decode_max),
              ("chat2", [{"role": "user", "content": chat2}], args.decode_max)]
    if args.read8k:
        probes.append(("read8k", [{"role": "user", "content": Path(args.read8k).read_text()}], 8))

    exe = args.exe or os.environ.get("SAGUARO_TEST_EXE")
    switches = ",".join(f"{k}={v}" for k, v in sorted({**off_env, **on_env}.items()))

    print(f"switch-ab: load={args.load} host={args.host} engine={family} port={args.port} out={out}")
    exe_shown = exe or "the config's own exe (the install's engine - the candidate only if the install IS the build)"
    print(f"  config {cfg_path}  exe {exe_shown}")
    print(f"  off arm: {off_env}")
    print(f"  on  arm: {on_env}")
    print(f"  exactness={args.exactness}" + (f"  kl-cmd={args.kl_cmd!r}" if args.kl_cmd else "") +
          f"  reps={args.reps}  band={args.speed_band}%")
    print(f"  need-lines (ON arm): {args.need_line or '(none)'}")
    print(f"  probes: {', '.join(n for n, _, _ in probes)}   gpu-state: {args.gpu_state_cmd or '(none)'}")

    if args.dry_run:
        owed = owed_assets(args)
        print()
        print("dry-run: nothing built, nothing run, nothing written.  A real run would:")
        print(f"  run {2 * max(1, args.reps)} arms interleaved (off,on,...) on the engine above, each through "
              f"cardrun's test copy on port {args.port}")
        for o in owed:
            print(f"  owed: {o}")
        return 0

    if not exe and not os.environ.get("SAGUARO_TEST_EXE"):
        print(f"WARNING: no --exe / SAGUARO_TEST_EXE - both arms run the config's own exe ({cfg.get('exe')}, "
              f"the install's engine); that is the candidate only if the install IS the 1.3.6 build", flush=True)
    if not args.read8k:
        print("NOTE: no --read8k - the load runs without the 8K read; the row's read column says '-'", flush=True)

    port_guard(args, cfg)
    held = cardrun.port_pids(args.port)
    if held:
        raise SystemExit(f"port {args.port} is held by {held} - stop it or pick another (--port)")
    out.mkdir(parents=True, exist_ok=True)

    saved_env = dict(os.environ)
    results = {"load": args.load, "host": args.host, "engine": family, "port": args.port,
               "exactness": args.exactness, "reps": args.reps, "arms": []}
    try:
        for i in range(max(1, args.reps)):
            for arm, aenv in (("off", off_env), ("on", on_env)):
                run = 2 * i + (1 if arm == "off" else 2)
                aout = out / "arms" / f"{arm}-{run}"
                print(f"measuring {args.load} arm={arm} run={run} ...", flush=True)
                cfg_src = write_arm_config(cfg, aenv, aout)
                try:
                    res = measure_arm(cfg_src, aout, args.port, exe, probes, args.python,
                                      args.need_line if arm == "on" else [], args.gpu_state_cmd)
                except Exception as e:                       # a dead server / a refused start is the load's FAIL
                    res = {"exe": exe, "error": str(e), "probes": {}, "arm": arm, "run": run}
                res.update({"arm": arm, "run": run})
                results["arms"].append(res)
                (aout / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
    (out / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    with open(out / "runs.jsonl", "w", encoding="utf-8") as fh:
        for a in results["arms"]:
            fh.write(json.dumps(a) + "\n")

    fig = load_figures(results)
    row = load_row(args.load, args.host, family, fig, switches, args.speed_band, args.exactness)
    print()
    print(ROW_HEAD)
    print(ROW_SEP)
    print(row)
    if args.results:
        update_results(args.results, [row])
        print(f"rows updated in {args.results}")
    print(f"results: {out / 'results.json'}")

    # ---- the one PASS/FAIL line: a clean run + the on-arm need-lines + the exactness gate.  Speed is reported.
    errs = [a["error"] for a in results["arms"] if a.get("error")]
    missing = sorted({ln for a in results["arms"] if a["arm"] == "on"
                      for ln in (a.get("need_lines_missing") or [])})
    exact = fig["exact"] if fig else None
    ok = True
    why = []
    if errs:
        ok = False
        why.append(f"a run failed: {errs[0]}")
    if missing:
        ok = False
        why.append(f"the ON arm's log lacks the need-line(s): {', '.join(missing)} - the switch never took effect")
    if args.exactness == "identity" and exact is False:
        ok = False
        why.append("the greedy answer shas DIFFER across the arms (an identity load - red until explained)")
    if not results["arms"]:
        ok = False
        why.append("no arm ran")
    if ok:
        detail = {"identity": "identity held", "kl": "kl-owed (the shas are not the gate)",
                  "report": "reported, no gate"}[args.exactness]
        line = f"{args.load} on {args.host} ({family}): clean run, on-arm lines present, exactness {detail}"
    else:
        line = "; ".join(why)
    return cardrun.verdict(ok, line)


if __name__ == "__main__":
    sys.exit(main())