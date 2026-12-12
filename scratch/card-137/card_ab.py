#!/usr/bin/env python3
"""scratch/card-137/card_ab.py - the 1.3.7 card batch's A/B runner (PLAN-card-prep-137 step 2).

One engine build (SAGUARO_TEST_EXE or --build - the batch's rule: ONE build, the arms are env), one test copy
per arm per rep (cardrun: its own engine log, its own session/var folder under --out, no api_key, the port set -
never the live box's sessions), the arm's env set EXPLICITLY per start (=1 on / =0 off, never unset - the
p40_sweep lesson), and the arm order ROTATED per rep so a warming card or a neighbour's job cannot favour an
arm: reps run A/B/A/B... with the order rotating (burst_edit_ab.py's shape).

The cases (the plan's per-port list, from each branch's REPORT card-test section):
  solo        - one greedy ~2K-prompt decode (256 tokens), the engine's own serve line's decode tok/s
  two_chats   - two different ~2K prompts at once, greedy 256 each: the total tok/s (--bench-parallel's shape)
  read30k     - a ~30K-token prompt read (32 tokens out): the read's tok/s; sized by /tokenize, not an estimate
  read100k    - the same at ~100K tokens
  returning   - turn 1 answered, then the reply carried BACK re-rendered + a new turn, streamed for TTFT:
                port-conv-reuse's card test (the splice line, cached_tokens) and the returning-turn figure
  edit        - the burst-edit starter corpus (corpus.py's six entries): the edit/rewrite turn

Gates: EXACTNESS - for every arm the registry marks exact, its answers must be byte-identical to the first
arm's per rep (the ports' own claim: the switch changes only which tokens are drafted / which window verifies);
ANSWERED - every request finished at a natural stop. SPEED is reported, never required (the dflash_vs_mtp /
burst_edit_ab precedent): per arm the decode tok/s, the read tok/s and the deltas against the first arm.

Clocks (--lock-clocks, opt-in - production box, p40_sweep's rule): CUDA holds the config's cards at their max
clocks (sudo nvidia-smi -lgc/-lmc, given back on exit); on a HIP box (rocm-smi, no nvidia-smi) it asks
rocm-smi --setperflevel high best-effort and says what it did. The runner itself never touches a GPU: it starts
servers and speaks HTTP; the card work is the engine's on the box this runs on.

    SAGUARO_TEST_EXE=<candidate build> python3 scratch/card-137/card_ab.py CONFIG --port 8092 --ports df2-qwen4
    python3 scratch/card-137/card_ab.py CONFIG --port 8092 --ports gfx12-defaults --dry-run   # the plan only

--dry-run prints the arms x cases x rough wall estimate and starts NOTHING. Exit: 0 the gates passed,
1 a gate failed, 2 a bad shape / config / arm choice."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "card_tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cardrun          # noqa: E402
import corpus           # noqa: E402

HERE = Path(__file__).resolve().parent
REGISTRY = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))

# the engine's per-request serve line (generate.cpp, stderr -> the log) and the batch slot's counterpart:
# burst_edit_ab.py's parsers, carried unchanged (the house reading of the engine's own figures)
import re  # noqa: E402
SERVE_RE = re.compile(
    r"saguaro serve: prompt (?P<prompt>\d+) tokens = (?P<reused>\d+) reused \+ (?P<read>\d+)"
    r"(?: of (?P<readof>\d+))? read in (?P<pms>\d+) ms \((?P<pts>[\d.]+) tok/s\), "
    r"(?P<gen>\d+) generated in (?P<dms>\d+) ms \((?P<dts>[\d.]+) tok/s\)"
    r"(?: \(the first token only: batch slot (?P<moved>\d+) writes the rest\))?"
    r", drafts accepted (?P<acc>\d+) of (?P<off>\d+), (?P<ckpt>\d+) checkpoints"
    r"(?: \(cancelled\))?")
BATCH_RE = re.compile(
    r"saguaro batch: slot (?P<slot>\d+)'s answer done \((?P<fin>\w+)\): (?P<gen>\d+) generated in "
    r"(?P<dms>[\d.]+) ms \((?P<dts>[\d.]+) tok/s\), drafts accepted (?P<acc>\d+) of (?P<off>\d+)")

# rough per-case seconds, by host class (docs/BENCHMARKS.md's own figures; --dry-run prints them as estimates)
ESTIMATE = {
    "mangonel": {"load": 90, "solo": 12, "two_chats": 25, "read30k": 45, "read100k": 150, "returning": 8, "edit": 90},
    "mortar":   {"load": 50, "solo": 5, "two_chats": 10, "read30k": 12, "read100k": 40, "returning": 5, "edit": 45},
    "paul":     {"load": 100, "solo": 12, "two_chats": 25, "read30k": 40, "read100k": 130, "returning": 8, "edit": 100},
    "mac":      {"load": 60, "solo": 12, "two_chats": 25, "read30k": 50, "read100k": 170, "returning": 8, "edit": 100},
    "unknown":  {"load": 90, "solo": 12, "two_chats": 25, "read30k": 45, "read100k": 150, "returning": 8, "edit": 90},
}


def arg_value(args: list, flag: str):
    """The value the args give `flag` (last occurrence wins - the engine's sequential parse), or None."""
    for i in range(len(args) - 1, -1, -1):
        if str(args[i]) == flag:
            if i + 1 < len(args) and not str(args[i + 1]).startswith("-"):
                return str(args[i + 1])
            return None
    return None


def max_context(cfg: dict, default: int = 32768) -> int:
    for flag in ("--max-context", "--ctx"):
        v = arg_value(cfg.get("args") or [], flag)
        if v is not None and v.isdigit():
            return int(v)
    return default


def parse_serve_line(line: str):
    m = SERVE_RE.search(line)
    if not m:
        return None
    g = m.groupdict()
    return {"generated": int(g["gen"]), "decode_ms": int(g["dms"]), "decode_tok_s": float(g["dts"]),
            "prompt": int(g["prompt"]), "reused": int(g["reused"]), "read_ms": int(g["pms"]),
            "read_tok_s": float(g["pts"]), "accepted": int(g["acc"]), "offered": int(g["off"]),
            "cancelled": line.rstrip().endswith("(cancelled)"), "moved": g["moved"] is not None}


def parse_batch_line(line: str):
    m = BATCH_RE.search(line)
    if not m:
        return None
    g = m.groupdict()
    return {"generated": int(g["gen"]), "decode_ms": float(g["dms"]), "decode_tok_s": float(g["dts"]),
            "prompt": 0, "reused": 0, "read_ms": 0, "read_tok_s": 0.0, "accepted": int(g["acc"]),
            "offered": int(g["off"]), "cancelled": g["fin"] != "stop", "moved": True}


def parse_run(engine_log: str) -> list:
    out = []
    for line in engine_log.splitlines():
        r = parse_serve_line(line)
        if r is None:
            r = parse_batch_line(line)
        if r is not None:
            out.append(r)
    return out


# ------------------------------------------------------------------------------------------- the cases
def case_solo(port: int, model: str, no_think: bool) -> dict:
    msgs = corpus.solo_messages()
    body = {"model": model, "temperature": 0, "max_tokens": 256, "messages": msgs}
    if no_think:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    t0 = time.monotonic()
    reply = cardrun.ask(port, body)
    text, finish, cached = cardrun.answer_of(reply)
    return {"case": "solo", "text": text, "finish": finish, "cached": cached, "wall_s": time.monotonic() - t0,
            "prompt_tokens": len(msgs)}


def _one_chat(port: int, model: str, which: int, no_think: bool) -> dict:
    msgs = corpus.two_chat_messages(which)
    body = {"model": model, "temperature": 0, "max_tokens": 256, "messages": msgs}
    if no_think:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    t0 = time.monotonic()
    reply = cardrun.ask(port, body)
    text, finish, cached = cardrun.answer_of(reply)
    return {"text": text, "finish": finish, "wall_s": time.monotonic() - t0, "cached": cached}


def case_two_chats(port: int, model: str, no_think: bool) -> dict:
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_one_chat, port, model, 1, no_think)
        f2 = pool.submit(_one_chat, port, model, 2, no_think)
        r1, r2 = f1.result(), f2.result()
    wall = time.monotonic() - t0
    return {"case": "two_chats", "texts": [r1["text"], r2["text"]],
            "finishes": [r1["finish"], r2["finish"]], "wall_s": wall}


def _calibrated_read(port: int, model: str, target: int, seed: int, no_think: bool, mc: int,
                     max_tokens: int = 32) -> dict:
    """One long read, the prompt sized by the server's own /tokenize (two calibrations at most, then the
    measured count is what the table reports - the figure is the server's, not an estimate)."""
    scale = 1.0
    msgs = count = 0
    for attempt in range(3):
        msgs = corpus.read_messages(target, seed, scale)
        count, max_model_len = cardrun.tokenize_count(port, msgs)
        if count == 0:
            raise RuntimeError("the server's /tokenize answered 0 - the prompt is empty or the template failed")
        why = cardrun.context_guard(mc, count, max_tokens)
        if why:
            raise RuntimeError(why)
        ratio = target / count
        if abs(ratio - 1.0) <= 0.10 or attempt == 2:
            break
        scale *= ratio
    body = {"model": model, "temperature": 0, "max_tokens": max_tokens, "messages": msgs}
    if no_think:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    t0 = time.monotonic()
    reply = cardrun.ask(port, body)
    text, finish, cached = cardrun.answer_of(reply)
    return {"case": "read", "target": target, "tokens": count, "text": text, "finish": finish,
            "cached": cached, "wall_s": time.monotonic() - t0}


def case_returning(port: int, model: str, no_think: bool) -> dict:
    """Turn 1 answered, then the reply carried back + a new turn, streamed for the time-to-first-token
    (port-conv-reuse's card test shape: the server window's splice line is read off the serve log by the
    runner; cached_tokens is the reuse the server reports)."""
    msgs = corpus.returning_messages()
    body = {"model": model, "temperature": 0, "max_tokens": 128, "messages": msgs}
    if no_think:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    reply = cardrun.ask(port, body)
    text1, finish1, _ = cardrun.answer_of(reply)
    hist = msgs + [{"role": "assistant", "content": text1},
                   {"role": "user", "content": corpus.RETURNING_FOLLOWUP}]
    body2 = {"model": model, "temperature": 0, "max_tokens": 128, "messages": hist}
    if no_think:
        body2["chat_template_kwargs"] = {"enable_thinking": False}
    first: list = []
    t0 = time.monotonic()

    def on_token(n: int, t: float) -> None:
        if not first:
            first.append(t)

    text2 = cardrun.stream_tokens(port, body2, on_token)
    wall = time.monotonic() - t0
    ttft = (first[0] - t0) if first else wall
    # the finish reason of the streamed turn: a non-stream answer would carry it; the stream's DONE carries none
    return {"case": "returning", "text": text2, "finish": "stop" if text2 else "empty", "ttft_s": ttft,
            "wall_s": wall}


def case_edit(port: int, model: str, entries: list, no_think: bool) -> dict:
    texts, finishes = [], []
    for e in entries:
        body = {"model": model, "temperature": 0, "max_tokens": e["max_new"], "messages": e["messages"]}
        if no_think:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        reply = cardrun.ask(port, body)
        text, finish, _ = cardrun.answer_of(reply)
        texts.append({"name": e["name"], "text": text})
        finishes.append(finish)
    return {"case": "edit", "texts": texts, "finishes": finishes}


def run_case(port: int, model: str, name: str, no_think: bool, entries: list | None, mc: int) -> dict:
    if name == "solo":
        return case_solo(port, model, no_think)
    if name == "two_chats":
        return case_two_chats(port, model, no_think)
    if name == "read30k":
        return _calibrated_read(port, model, 30000, corpus.SEED, no_think, mc)
    if name == "read100k":
        return _calibrated_read(port, model, 100000, corpus.SEED + 1, no_think, mc)
    if name == "returning":
        return case_returning(port, model, no_think)
    if name == "edit":
        return case_edit(port, model, entries or [], no_think)
    raise ValueError(f"unknown case: {name}")


# ------------------------------------------------------------------------------------------- one arm's one rep
def run_arm(port_name: str, arm: dict, rep: int, cfg: dict, cases: list, out: Path, port: int,
            exe: str | None, no_think: bool, entries: list | None) -> dict:
    """One arm's one rep: a fresh test copy with the arm's env set explicitly, the cases asked greedily, the
    engine's own serve lines read off its log.  The caller's server lifecycle is the runner's (one start per
    arm per rep)."""
    run_cfg = json.loads(json.dumps(cfg))
    env = dict(run_cfg.get("env") or {})
    env.update(arm["env"])                          # explicit per arm, never unset
    run_cfg["env"] = env
    arm_out = out / port_name / arm["name"] / f"rep{rep}"
    arm_out.mkdir(parents=True, exist_ok=True)
    sess = arm_out / "sessions"
    if sess.is_dir():
        shutil.rmtree(sess)                         # a re-run starts with no saved conversations (house rule)
    sess.mkdir(exist_ok=True)
    tc = cardrun.test_config(run_cfg, arm_out, port, exe=exe)
    cfg_path = arm_out / "config.json"
    cfg_path.write_text(json.dumps(tc, indent=1), encoding="utf-8")
    mc = max_context(tc)
    srv = cardrun.CardServer(cfg_path, port, arm_out)
    results: dict = {}
    t_arm = time.monotonic()
    try:
        srv.start()
        srv.wait_ready()
        model = cardrun.model_id(port)
        for name in cases:
            if name in ("read30k", "read100k"):
                target = 30000 if name == "read30k" else 100000
                why = cardrun.context_guard(mc, target + 64, 32)
                if why:
                    raise RuntimeError(f"arm {arm['name']} case {name}: {why}")
            results[name] = run_case(port, model, name, no_think, entries, mc)
            print(f"  [{arm['name']}] {name}: {results[name].get('wall_s', 0):.1f} s", flush=True)
        engine_log = srv.read_engine_log()
        serve_log = srv.read_serve_log()
    finally:
        srv.stop()
    runs = parse_run(engine_log)
    splice = serve_log.count("the reply the client sent back is the engine's own")
    return {"port": port_name, "arm": arm["name"], "rep": rep, "exe": exe, "results": results,
            "runs": runs, "splice_lines": splice, "wall_s": time.monotonic() - t_arm}


# ------------------------------------------------------------------------------------------- clocks
def _which(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def lock_clocks(cfg: dict, log) -> tuple:
    """(--lock-clocks, opt-in): CUDA - the config's cards at their max clocks (sudo nvidia-smi -lgc/-lmc,
    given back on exit, p40_sweep's rule); HIP box (rocm-smi, no nvidia-smi) - rocm-smi --setperflevel high,
    best-effort, said here.  Returns a restore callable.  Never fatal: a box without sudo or without the tool
    gets a NOTE, not a dead run (the figures then carry the clock caveat)."""
    if not _which("nvidia-smi"):
        if _which("rocm-smi"):
            log("clocks: HIP box - asking rocm-smi --setperflevel high (best-effort)")
            try:
                subprocess.run(["rocm-smi", "--setperflevel", "high"], capture_output=True, text=True, timeout=30)
            except (OSError, subprocess.SubprocessError) as e:
                log(f"clocks: rocm-smi --setperflevel failed ({e}) - the figures carry the clock caveat")
            return lambda: None
        log("clocks: no nvidia-smi / rocm-smi here - NOTHING locked, the figures carry the clock caveat")
        return lambda: None
    gpus = cfg.get("gpu")
    gpus = [str(g) for g in gpus] if isinstance(gpus, list) and gpus else ["0"]
    taken = []
    for g in gpus:
        try:
            q = subprocess.run(["nvidia-smi", "--query-gpu=clocks.max.sm,clocks.max.mem",
                                "--format=csv,noheader,nounits", "-i", g],
                               capture_output=True, text=True, timeout=25).stdout.strip().splitlines()
            if not q:
                log(f"clocks: card {g} answered nothing - not locked")
                continue
            msm, mem = [x.strip() for x in q[0].split(",")]
            for flag, val in ((f"-lgc {msm},{msm}", None), (f"-lmc {mem},{mem}", None)):
                r = subprocess.run(["sudo", "nvidia-smi"] + flag.split() + ["-i", g],
                                   capture_output=True, text=True, timeout=60)
                if r.returncode == 0:
                    taken.append((g, flag.split()[0]))
            log(f"clocks: card {g} held at its max (sm {msm}, mem {mem})"
                + ("" if taken else " - the lock commands failed (sudo?), the figures carry the caveat"))
        except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
            log(f"clocks: card {g} could not be locked ({e}) - the figures carry the clock caveat")

    def restore():
        for g, flag in taken:
            cmd = ["sudo", "nvidia-smi", "-rgc" if flag == "-lgc" else "-rmc", "-i", g]
            try:
                subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            except (OSError, subprocess.SubprocessError):
                pass
        if taken:
            log("clocks: given back (" + ", ".join(f"{g}:{f}" for g, f in taken) + ")")

    return restore


# ------------------------------------------------------------------------------------------- grading
def _case_texts(res: dict, name: str) -> list:
    """The comparable answer list of one case result (one text, two texts, or the edit entries' texts)."""
    r = res["results"].get(name)
    if not r:
        return []
    if "texts" in r and r["case"] == "edit":
        return [t["text"] for t in r["texts"]]
    if "texts" in r:
        return list(r["texts"])
    return [r.get("text", "")]


def grade(port_name: str, results: dict, reps: int, arms: list, base_arm: str) -> tuple:
    """(ok, the lines).  results maps arm -> [run_arm's returns per rep].  EXACTNESS: every exact arm's every
    case byte-identical to the base arm's per rep; ANSWERED: every request finished at a natural stop.  The
    speed table is reported, never required."""
    bad, lines = [], []
    exact_arms = [a for a in arms if a != base_arm and ARM_EXACT.get((port_name, a), False)]
    for arm in arms:
        if len(results.get(arm) or []) != reps:
            bad.append(f"arm {arm} has {len(results.get(arm) or [])} reps, asked for {reps}")
    cases = REGISTRY.get("cases_all", [])
    for rep in range(reps):
        base = results[base_arm][rep]
        for arm in arms:
            r = results[arm][rep]
            for name in cases:
                if name not in base["results"]:
                    continue
                bt, at = _case_texts(base, name), _case_texts(r, name)
                if arm in exact_arms and at != bt:
                    bad.append(f"rep{rep} arm {arm} case {name}: answers differ from {base_arm} "
                               f"({sum(1 for x, y in zip(bt, at) if x != y)} of {max(len(bt), len(at))} entries) "
                               f"- the port claims greedy token equality; any diff is a FAIL")
            for name, res in r["results"].items():
                if name == "edit":
                    # the corpus's own gate (burst_edit_ab's ANSWERED): every entry to a natural stop
                    unfinished = [e["name"] for e, f in zip(res["texts"], res["finishes"]) if f != "stop"]
                elif name == "two_chats":
                    unfinished = [f"chat{i + 1}" for i, t in enumerate(res["texts"]) if not t]
                else:
                    # solo / reads / returning: answered (a non-empty answer); a read's "length" at its 32-token
                    # cap is the cap doing its job, not a failure
                    unfinished = [] if res.get("text") else [name]
                if unfinished:
                    bad.append(f"rep{rep} arm {arm} case {name}: not answered: {', '.join(map(str, unfinished))}")
    # the speed table: per arm, the summed decode + read figures over the reps
    lines.append(f"{'arm':12s} {'decode tok/s':>12s} {'read tok/s':>11s} {'30K s':>7s} {'100K s':>7s} "
                 f"{'ret TTFT':>9s} {'arm wall s':>10s}")
    for arm in arms:
        dec_g = dec_ms = read_g = read_ms = 0.0
        t30 = t100 = ttft = wall = 0.0
        for r in results[arm]:
            for run in r["runs"]:
                if run["decode_ms"]:
                    dec_g += run["generated"]
                    dec_ms += run["decode_ms"]
                if run["read_ms"]:
                    read_g += run["prompt"] - run["reused"]
                    read_ms += run["read_ms"]
            for name in ("read30k", "read100k"):
                res = r["results"].get(name)
                if res:
                    if name == "read30k":
                        t30 = max(t30, res["wall_s"])
                    else:
                        t100 = max(t100, res["wall_s"])
            ret = r["results"].get("returning")
            if ret:
                ttft = max(ttft, ret.get("ttft_s", 0.0))
            wall += r["wall_s"]
        n = max(1, len(results[arm]))
        dts = (dec_g / (dec_ms / 1000.0)) if dec_ms else None
        rts = (read_g / (read_ms / 1000.0)) if read_ms else None
        lines.append(f"{arm:12s} {(f'{dts:.1f}' if dts else '?'):>12s} {(f'{rts:.1f}' if rts else '?'):>11s} "
                     f"{t30:>7.1f} {t100:>7.1f} {ttft:>9.2f} {wall / n:>10.1f}")
        if arm != base_arm and dts and base_arm in results:
            bg = bm = 0.0
            for r in results[base_arm]:
                for run in r["runs"]:
                    if run["decode_ms"]:
                        bg += run["generated"]
                        bm += run["decode_ms"]
            bts = (bg / (bm / 1000.0)) if bm else None
            if bts:
                lines.append(f"  {arm} vs {base_arm}: {(dts - bts) / bts * 100.0:+.1f}% decode tok/s")
    same = not any("differ from" in b for b in bad)
    lines.append(f"exactness: {'all exact arms byte-identical to ' + base_arm if same else 'DIFFERS'}")
    return (not bad, ("; ".join(bad) + " | " if bad else "") + " || ".join(lines))


# the registry's exactness flags, resolved once (port, arm) -> bool: an arm's own "exact" wins when it sets
# one (the A/B knobs that claim nothing, e.g. df2-attn-nc), else the port's claim carries
ARM_EXACT = {}
for _p, _e in REGISTRY.get("ports", {}).items():
    for _a in _e.get("arms", []):
        ARM_EXACT[(_p, _a["name"])] = bool(_a["exact"]) if "exact" in _a else bool(_e.get("exact", False))


def preflight(cfg: dict, port_name: str, cases: list) -> list:
    bad = []
    fam = cardrun.family_of(cfg)
    if fam != "qfn":
        bad.append(f"this batch is for the QFN engine; {cfg.get('exe', '?')} is family {fam}")
    if not (os_environ_build()):
        bad.append("no build named: set SAGUARO_TEST_EXE or pass --build (the batch's rule: ONE build, the arms "
                   "are env - a row cannot be read as the candidate's when the install's exe ran)")
    mc = max_context(cfg)
    for name in cases:
        if name == "read100k" and mc < 100000 + 64 + 8:
            bad.append(f"read100k needs --max-context >= 100072; the config says {mc} - raise it, never shrink "
                       f"the context under the prompt")
        if name == "read30k" and mc < 30000 + 64 + 8:
            bad.append(f"read30k needs --max-context >= 30072; the config says {mc}")
    return bad


def os_environ_build() -> str:
    import os
    return os.environ.get("SAGUARO_TEST_EXE", "")


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="scratch/card-137/card_ab.py", description=__doc__.splitlines()[0])
    ap.add_argument("config", help="the run config JSON (the one the live server uses; it is only read)")
    ap.add_argument("--port", type=int, default=8092, help="the test copies' port (default 8092; the mortar "
                                                          "variant uses 8091)")
    ap.add_argument("--ports", default=None,
                    help="comma-separated port names of arms.json (default: every port; --host filters, --ports "
                         "narrows within it)")
    ap.add_argument("--host", default=None, choices=sorted(ESTIMATE), help="this box (the estimate + the host "
                                                                            "filter; mangonel/mortar/paul/mac)")
    ap.add_argument("--out", default="scratch/card-137/out", help="the run's folder (per port/arm/rep)")
    ap.add_argument("--cases", default=",".join(REGISTRY.get("cases_all", [])),
                    help="comma-separated cases of " + ",".join(REGISTRY.get("cases_all", [])))
    ap.add_argument("--arms", default=None, help="comma-separated arm names within --ports (default: the port's "
                                                 "own list, in registry order - the first is the base arm)")
    ap.add_argument("--reps", type=int, default=1, help="repetitions per port (the arm order rotates per rep)")
    ap.add_argument("--build", default=None, help="the ONE engine build (a binary or a build folder; default: "
                                                  "SAGUARO_TEST_EXE)")
    ap.add_argument("--corpus", default=str(HERE / "corpus-edit.jsonl"),
                    help="the edit-case corpus JSONL (written deterministically when absent)")
    ap.add_argument("--no-think", action="store_true", help="chat_template_kwargs enable_thinking=false")
    ap.add_argument("--lock-clocks", action="store_true", help="hold the cards at their max clocks (opt-in: a "
                                                               "production box; given back on exit)")
    ap.add_argument("--budget-s", type=int, default=300,
                    help="the soft per-arm budget (the plan: each arm <= 5 min on the shared boxes); an arm "
                         "over it prints a WARNING, never a kill")
    ap.add_argument("--dry-run", action="store_true", help="print the plan (ports x arms x cases x estimate) "
                                                           "and start NOTHING")
    ap.add_argument("--python", default=None, help="the interpreter that runs serve.server (default: PYTHON or "
                                                   "this one)")
    a = ap.parse_args(argv[1:])
    import os
    if a.build:
        os.environ["SAGUARO_TEST_EXE"] = a.build
    cfg_path = Path(a.config)
    if not cfg_path.is_file():
        print(f"no such config: {a.config}", file=sys.stderr)
        return 2
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"the config is not JSON: {e}", file=sys.stderr)
        return 2
    all_ports = REGISTRY.get("ports", {})
    wanted = [x.strip() for x in a.ports.split(",") if x.strip()] if a.ports else list(all_ports)
    unknown = [p for p in wanted if p not in all_ports]
    if unknown:
        print(f"unknown port(s): {', '.join(unknown)}; known: {', '.join(all_ports)}", file=sys.stderr)
        return 2
    if a.host:
        # --host filters; --ports (when given) narrows within it
        names = [p for p in wanted if a.host in all_ports[p].get("hosts", [])]
        if not names:
            print(f"no port of arms.json runs on {a.host}"
                  + (f" among {', '.join(wanted)}" if a.ports else "") + "; known hosts: "
                  + ", ".join(sorted({h for e in all_ports.values() for h in e.get("hosts", [])})),
                  file=sys.stderr)
            return 2
    else:
        names = wanted
    cases = [c.strip() for c in a.cases.split(",") if c.strip()]
    bad_cases = [c for c in cases if c not in REGISTRY.get("cases_all", [])]
    if bad_cases:
        print(f"unknown case(s): {', '.join(bad_cases)}; known: {', '.join(REGISTRY['cases_all'])}",
              file=sys.stderr)
        return 2
    per_port = {}
    for p in names:
        arms = ([x.strip() for x in a.arms.split(",") if x.strip()] if a.arms
                else [x["name"] for x in all_ports[p]["arms"]])
        known = [x["name"] for x in all_ports[p]["arms"]]
        bad = [x for x in arms if x not in known]
        if bad:
            print(f"port {p}: unknown arm(s) {', '.join(bad)}; known: {', '.join(known)}", file=sys.stderr)
            return 2
        per_port[p] = [next(x for x in all_ports[p]["arms"] if x["name"] == n) for n in arms]
    if a.dry_run:
        est = ESTIMATE.get(a.host or "unknown")
        print(f"card-137 dry run: config {a.config}, port {a.port}, out {a.out}, reps {a.reps}, "
              f"build {os_environ_build() or '(SAGUARO_TEST_EXE unset - the install exe would run)'}")
        for p, arms in per_port.items():
            hosts = ", ".join(all_ports[p].get("hosts", []))
            print(f"  port {p} (hosts: {hosts}) - {all_ports[p]['desc'].split('.')[0]}")
            for arm in arms:
                wall = est["load"] + sum(est.get(c, 0) for c in cases)
                print(f"    arm {arm['name']:12s} env {json.dumps(arm['env'])}  "
                      f"~{wall / 60:.1f} min/arm ({a.reps} rep(s); exact={ARM_EXACT.get((p, arm['name']))})")
            print(f"    cases: {', '.join(cases)}   estimate uses docs/BENCHMARKS.md's figures - rough")
        return 0
    bad = []
    for p in names:
        bad += [f"[{p}] {b}" for b in preflight(cfg, p, cases)]
    if bad:
        return cardrun.verdict(False, "; ".join(bad))
    exe = cardrun.test_exe(cfg)
    out = Path(a.out)
    corpus_path = Path(a.corpus)
    if not corpus_path.is_file():
        n = corpus.write_corpus(corpus_path)
        print(f"card-137: wrote the {n}-entry edit corpus to {corpus_path} (deterministic)")
    entries = corpus.load_corpus(corpus_path) if "edit" in cases else None
    log_lines = []

    def log(msg: str):
        print("card-137: " + msg, flush=True)

    log(f"config {a.config} on :{a.port}, exe {exe}, ports {', '.join(names)}, cases {', '.join(cases)}, "
        f"reps {a.reps}, out {out}")
    restore = lock_clocks(cfg, log) if a.lock_clocks else (lambda: None)
    results = {}
    t_start = time.monotonic()
    try:
        for rep in range(a.reps):
            for p in names:
                arms = per_port[p]
                order = arms[rep % len(arms):] + arms[:rep % len(arms)]   # rotate: a warming card cannot favour
                for arm in order:                                          # one arm, one start (the env is read
                    t0 = time.monotonic()                                  # at start), the base arm first in
                    log(f"rep{rep} port {p} arm {arm['name']} ({arm['desc']}) ...")   # registry order
                    r = run_arm(p, arm, rep, cfg, cases, out, a.port, exe, a.no_think, entries)
                    results.setdefault(p, {}).setdefault(arm["name"], []).append(r)
                    el = time.monotonic() - t0
                    if el > a.budget_s:
                        log(f"WARNING: arm {arm['name']} took {el / 60:.1f} min - over the {a.budget_s / 60:.0f} "
                            f"min budget (the shared boxes' rule); the figures stand, the window did not")
                    else:
                        log(f"arm {arm['name']} done in {el / 60:.1f} min")
    finally:
        restore()
    # grade per port and write the tables
    rc = 0
    summary = {}
    for p in names:
        arms = [x["name"] for x in per_port[p]]
        ok, line = grade(p, results[p], a.reps, arms, arms[0])
        rc |= 0 if ok else 1
        print(f"\n=== port {p}: {'PASS' if ok else 'FAIL'}\n{line}")
        summary[p] = {"arms": arms, "ok": ok, "table": line}
    (out / "results.json").write_text(json.dumps(
        {p: {arm: results[p][arm] for arm in results[p]} for p in names}, indent=1, default=str),
        encoding="utf-8")
    log(f"wrote {out / 'results.json'}; total wall {(time.monotonic() - t_start) / 60:.1f} min")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))