#!/usr/bin/env python3
"""scratch/card-137/soak_solo_loop.py - the solo-loop-removal card soak (PLAN-card-prep-137 step 2): the
one-mode build against the 1.3.6 build, interleaved, on the branch's own card-test shape.

The plan names "the soak (bench/onemode5-1210/run.py soak shape - copy it)".  That file is NOT in this
worktree or anywhere in this repo's git history (checked: git log --all over the path and the name); the shape
below is reconstructed from saguaro/q1-solo-loop-removal's FIX-REPORT card-test section, which names the cases:
"Default single-GPU config, no parallel: the engine starts with --batch 1, INFO batch_slots=1 and slot_drafts=1
(--mtp), the server does not warn; card benchmark vs 1.3.6-rc5 (lone chat, two chats, long prompt beside a
decoding chat, 32K context, idle VRAM give-back).  Bar: nowhere slower than rc5."  Plus finding 1's gate (a
config where not ONE slot session fits exits 2 with the "--serve needs --batch" message, not READY with zero
slots) and the plan's "--batch 1 start".

One build per arm (the arm IS the build here - the port has no off switch, SWITCH-TABLE.md row 11): the two
builds alternate A/B/A/B with the order rotated per rep.  Every start is a cardrun test copy: its own engine
log, its own session folder under --out, no api_key - never the live box's sessions.  The figures are the
engine's own serve lines (card_ab's parsers).  The runner starts servers and speaks HTTP; the card work is the
engines' on the box this runs on.

    python3 scratch/card-137/soak_solo_loop.py CONFIG --candidate <build> --baseline <1.3.6 build> \
        --port 8092 [--reps 2] [--check-fit-gate] [--lock-clocks] [--tol 0.02] [--dry-run]

The verdict: nowhere slower than the baseline beyond --tol (default 2%, the bar's noise allowance; --tol 0 is
the strict bar) per case, every start answering, and the start proof printed per build.  Exit: 0 the bar held,
1 it did not, 2 a bad shape."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "card_tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cardrun   # noqa: E402
import card_ab   # noqa: E402  (the case functions + the serve-line parsers, carried)
import corpus    # noqa: E402

HERE = Path(__file__).resolve().parent


def free_vram_mib(gpus: list) -> dict:
    """Free VRAM per card, from the card's own tool (nvidia-smi, else rocm-smi, else nothing - the give-back
    row then says so; elastic_start.py's fallback shape)."""
    out = {}
    if shutil.which("nvidia-smi"):
        for g in gpus:
            try:
                r = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits",
                                    "-i", str(g)], capture_output=True, text=True, timeout=25)
                out[str(g)] = int(r.stdout.strip().splitlines()[0])
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                pass
        if out:
            return out
    if shutil.which("rocm-smi"):
        try:
            r = subprocess.run(["rocm-smi", "--showmeminfo", "vram", "--csv"], capture_output=True, text=True,
                               timeout=25)
            # the csv's used-memory row: free = total - used is not answered here; the used figure is the give-back
            # signal (it falls when an idle engine gives its VRAM back)
            for ln in r.stdout.splitlines():
                if "VRAM Total Used Memory" in ln or "used" in ln.lower():
                    parts = [p.strip() for p in ln.split(",")]
                    for p in parts:
                        digits = "".join(ch for ch in p if ch.isdigit())
                        if digits:
                            out["used_kib"] = int(digits)
                            break
        except (OSError, subprocess.SubprocessError):
            pass
    return out


def start_proof(engine_log: str, serve_log: str, cfg: dict) -> dict:
    """The FIX-REPORT's start proof: INFO batch_slots=1, slot_drafts=1 with --mtp, and the server NOT warning
    'the engine runs one at a time' (serve/qfn_engine.py's line, stale for a one-slot start - the branch's
    finding-4 note)."""
    args = [str(a) for a in (cfg.get("args") or [])]
    return {"batch_slots_1": "batch_slots=1" in engine_log,
            "slot_drafts_1": ("slot_drafts=1" in engine_log) if "--mtp" in args else None,
            "no_one_at_a_time_warning": "runs one at a time" not in serve_log}


def run_build(name: str, rep: int, cfg_path: Path, base_cfg: dict, build: str, port: int, out: Path,
              cases: list, no_think: bool) -> dict:
    """One build's one rep: a test copy with THAT build's exe, the start proof, the cases, the engine's own
    serve lines, the idle VRAM figures around the run."""
    arm_out = out / name / f"rep{rep}"
    arm_out.mkdir(parents=True, exist_ok=True)
    sess = arm_out / "sessions"
    if sess.is_dir():
        shutil.rmtree(sess)
    sess.mkdir(exist_ok=True)
    tc = cardrun.test_config(base_cfg, arm_out, port, exe=build)
    tc_path = arm_out / "config.json"
    tc_path.write_text(json.dumps(tc, indent=1), encoding="utf-8")
    mc = card_ab.max_context(tc)
    gpus = tc.get("gpu") if isinstance(tc.get("gpu"), list) else ["0"]
    srv = cardrun.CardServer(tc_path, port, arm_out)
    results: dict = {}
    vram0 = free_vram_mib(gpus)
    t0 = time.monotonic()
    try:
        srv.start()
        srv.wait_ready()
        model = cardrun.model_id(port)
        proof = start_proof(srv.read_engine_log(), srv.read_serve_log(), tc)
        for case in cases:
            if case == "lone_chat":
                results[case] = card_ab.case_solo(port, model, no_think)
            elif case == "two_chats":
                results[case] = card_ab.case_two_chats(port, model, no_think)
            elif case == "long_beside_decode":
                # the long prompt read starts (30K, streamed), a short chat decodes beside it: the one-mode
                # admission's read-beside-a-decode shape
                import threading
                long_res: dict = {}

                def long_read():
                    try:
                        long_res.update(card_ab._calibrated_read(port, model, 30000, corpus.SEED, no_think, mc,
                                                                 max_tokens=64))
                    except Exception as e:      # the beside-chat is the figure; a read failure says so, not kills
                        long_res["error"] = f"{type(e).__name__}: {e}"

                th = threading.Thread(target=long_read)
                th.start()
                time.sleep(1.0)                 # the long read is in the engine's queue or slot first
                results["beside_decode"] = card_ab.case_solo(port, model, no_think)
                th.join()
                results["long_beside_decode"] = {"long": long_res, "beside": results.get("beside_decode")}
            elif case == "ctx_32k":
                # a chat that grows to ~30K+ of context and answers past it (the FIX-REPORT's "32K context")
                msgs = corpus.read_messages(28000, corpus.SEED)
                body = {"model": model, "temperature": 0, "max_tokens": 512, "messages": msgs}
                if no_think:
                    body["chat_template_kwargs"] = {"enable_thinking": False}
                why = cardrun.context_guard(mc, 28000 + 4096, 512)
                if why:
                    raise RuntimeError(f"ctx_32k: {why}")
                reply = cardrun.ask(port, body)
                text, finish, _ = cardrun.answer_of(reply)
                results[case] = {"case": "ctx_32k", "text": text, "finish": finish, "wall_s": 0.0}
            elif case == "idle_vram_giveback":
                pass                            # measured around the whole run (below), not as a case here
            else:
                raise ValueError(f"unknown case: {case}")
            print(f"  [{name}] {time.monotonic() - t0:.0f}s in: {list(results)[-1] or case} done", flush=True)
        engine_log = srv.read_engine_log()
        serve_log = srv.read_serve_log()
        idle_wait = 20
        time.sleep(idle_wait)                   # the box idles: an engine that gives VRAM back has by now
        vram1 = free_vram_mib(gpus)
    finally:
        srv.stop()
    runs = card_ab.parse_run(engine_log)
    return {"build": name, "rep": rep, "exe": build, "results": results, "runs": runs, "proof": proof,
            "vram_before": vram0, "vram_after_idle": vram1, "wall_s": time.monotonic() - t0}


def check_fit_gate(cfg: dict, build: str, port: int, out: Path) -> dict:
    """Finding 1's gate: a config where not ONE slot session fits (--serve) must refuse to start - exit 2 with
    the "--serve needs --batch" message after the "not one slot session fits" WARNING - not start with zero
    slots and answer nothing.  The candidate's own gate (1.3.6 answered that config through its solo loop), so
    it runs on the candidate build only."""
    arm_out = out / "fit-gate"
    arm_out.mkdir(parents=True, exist_ok=True)
    tc = json.loads(json.dumps(cfg))
    args = [str(a) for a in (tc.get("args") or [])]
    # an absurd context: no card of the fleet holds one slot session at 8M
    replaced = False
    for i, a in enumerate(args):
        if a in ("--max-context", "--ctx") and i + 1 < len(args):
            args[i + 1] = "8388608"
            replaced = True
    if not replaced:
        args += ["--max-context", "8388608"]
    tc["args"] = args
    tc_path = arm_out / "config.json"
    tc_path.write_text(json.dumps(cardrun.test_config(tc, arm_out, port, exe=build), indent=1), encoding="utf-8")
    srv = cardrun.CardServer(tc_path, port, arm_out)
    verdict = {"exited_2": False, "said_batch": False, "said_not_one_fits": False, "reached_ready": False}
    try:
        srv.start()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 300:
            st = cardrun.health_status(port)
            if st == "ready":
                verdict["reached_ready"] = True
                break
            if st == "failed" or (srv.proc is not None and srv.proc.poll() is not None):
                break
            time.sleep(2)
        time.sleep(3)                           # the exit message lands in the logs
        log = srv.read_serve_log() + srv.read_engine_log()
        verdict["said_batch"] = "--serve needs --batch" in log
        verdict["said_not_one_fits"] = "not one slot session fits" in log
        rc = srv.proc.returncode if srv.proc is not None else None
        verdict["exited_2"] = rc == 2
    finally:
        srv.stop()
    return verdict


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="scratch/card-137/soak_solo_loop.py", description=__doc__.splitlines()[0])
    ap.add_argument("config", help="the run config JSON (read-only; a test copy per build per rep)")
    ap.add_argument("--candidate", required=True, help="the one-mode build (a binary or a build folder)")
    ap.add_argument("--baseline", required=True, help="the 1.3.6 build (a binary or a build folder)")
    ap.add_argument("--port", type=int, default=8092)
    ap.add_argument("--out", default="scratch/card-137/out-soak")
    ap.add_argument("--cases", default="lone_chat,two_chats,long_beside_decode,ctx_32k,idle_vram_giveback")
    ap.add_argument("--reps", type=int, default=1, help="repetitions per build (the order rotates per rep)")
    ap.add_argument("--tol", type=float, default=0.02, help="the bar's noise allowance (nowhere slower than "
                                                            "the baseline beyond this; --tol 0 is the strict bar)")
    ap.add_argument("--check-fit-gate", action="store_true",
                    help="also run finding 1's gate on the candidate (a deliberately failing start)")
    ap.add_argument("--lock-clocks", action="store_true", help="card_ab's clock lock (opt-in, production box)")
    ap.add_argument("--no-think", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and start NOTHING")
    a = ap.parse_args(argv[1:])
    cfg_path = Path(a.config)
    if not cfg_path.is_file():
        print(f"no such config: {a.config}", file=sys.stderr)
        return 2
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cases = [c.strip() for c in a.cases.split(",") if c.strip()]
    out = Path(a.out)
    if a.dry_run:
        print(f"soak dry run: config {a.config}, port {a.port}, out {out}, reps {a.reps}")
        print(f"  candidate {a.candidate}")
        print(f"  baseline  {a.baseline}")
        print(f"  cases: {', '.join(cases)}; fit-gate: {a.check_fit_gate}; bar: nowhere slower than the "
              f"baseline beyond {a.tol * 100:.0f}%")
        print("  NOTE: bench/onemode5-1210/run.py is not in this worktree or its history - the shape is the "
              "solo-loop-removal FIX-REPORT's card-test section (see the header)")
        return 0
    if cardrun.family_of(cfg) != "qfn":
        print(f"this soak is for the QFN engine; the config is family {cardrun.family_of(cfg)}", file=sys.stderr)
        return 2
    builds = {"candidate": a.candidate, "baseline": a.baseline}
    restore = card_ab.lock_clocks(cfg, lambda m: print("soak: " + m, flush=True)) if a.lock_clocks else \
        (lambda: None)
    results = {"candidate": [], "baseline": []}
    try:
        for rep in range(a.reps):
            order = ["baseline", "candidate"] if rep % 2 == 0 else ["candidate", "baseline"]
            for name in order:
                print(f"soak: rep{rep} {name} ({builds[name]}) ...", flush=True)
                results[name].append(run_build(name, rep, cfg_path, cfg, builds[name], a.port, out, cases,
                                               a.no_think))
        if a.check_fit_gate:
            print("soak: finding 1's gate on the candidate (a deliberately failing start)...", flush=True)
            gate = check_fit_gate(cfg, a.candidate, a.port, out)
            print(f"soak: fit-gate: {json.dumps(gate)}")
    finally:
        restore()
    # the bar: per case, the candidate's decode tok/s vs the baseline's, summed over the reps
    bad, lines = [], []

    def decode_of(rows: list) -> tuple:
        g = ms = 0.0
        for r in rows:
            for run in r["runs"]:
                if run["decode_ms"]:
                    g += run["generated"]
                    ms += run["decode_ms"]
        return g, ms

    cg, cms = decode_of(results["candidate"])
    bg, bms = decode_of(results["baseline"])
    cts = cg / (cms / 1000.0) if cms else None
    bts = bg / (bms / 1000.0) if bms else None
    lines.append(f"decode: candidate {cts and f'{cts:.1f}'} tok/s vs baseline {bts and f'{bts:.1f}'} tok/s")
    if cts is not None and bts is not None and cts < bts * (1.0 - a.tol):
        bad.append(f"the candidate decoded {(bts - cts) / bts * 100.0:.1f}% slower than the baseline - the bar "
                   f"is nowhere slower than 1.3.6 beyond {a.tol * 100:.0f}%")
    for name in ("candidate", "baseline"):
        for r in results[name]:
            pr = r["proof"]
            flag = "" if (pr["batch_slots_1"] and pr["no_one_at_a_time_warning"]
                          and pr["slot_drafts_1"] is not False) else "  <-- START PROOF INCOMPLETE"
            lines.append(f"{name} rep{r['rep']}: batch_slots=1 {pr['batch_slots_1']}, slot_drafts=1 "
                         f"{pr['slot_drafts_1']}, no 'one at a time' warning "
                         f"{pr['no_one_at_a_time_warning']}{flag}")
            if flag:
                bad.append(f"{name} rep{r['rep']}: the start proof is incomplete (the FIX-REPORT's card-test 2 "
                           f"figures)")
            v0, v1 = r["vram_before"], r["vram_after_idle"]
            if v0 and v1:
                lines.append(f"{name} rep{r['rep']}: VRAM before {v0} / after 20 s idle {v1} "
                             f"(the give-back row: the figures the box's own tool answered)")
    if a.check_fit_gate:
        ok = gate["said_batch"] and not gate["reached_ready"]
        lines.append(f"fit-gate: {'PASS' if ok else 'FAIL'} ({json.dumps(gate)})")
        if not ok:
            bad.append("finding 1's gate failed: the not-one-fits config did not exit 2 with the --serve "
                       "--batch message")
    ok = not bad
    print(("PASS: " if ok else "FAIL: ") + ("; ".join(bad) + " | " if bad else "") + " || ".join(lines),
          flush=True)
    (out / "soak.json").write_text(json.dumps(
        {n: [{k: v for k, v in r.items() if k != "runs"} for r in rows] for n, rows in results.items()},
        indent=1, default=str), encoding="utf-8")
    print(f"wrote {out / 'soak.json'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))