#!/usr/bin/env bash
# scratch/port-poly-batchmtp-prefix/run.sh - the manager's card-window script for port-poly-batchmtp-prefix
# (PLAN-port-poly-batchmtp-prefix.md): PolyStrata PRs 570 + 545 (REPORT-up-poly-1207 top-10 item 8).
# The task ported NO code: the audit found PR 570's buffer-sizing bug classes (at_rows / step_h_ / moe_card
# scratch when card_rows > buf_rows) have no counterpart here - every --batch-mtp buffer in this tree counts
# the 2-rows-per-slot window (generate.cpp:16338, :16311-16315, :11141, :11231; verify.cpp:873, :883-903,
# :1026; batch_rows.hpp:18 enforces S <= max_t), there is no moe_card / card-MoE scratch to undersize, and
# the MTP row stride is HCN = hc*n_embd throughout (mtp.cpp:538, :1443).  PR 545's automatic shared-prefix
# LRU is the survey's own IDEA row (we have pinned-prefix + frontend reuse: pin=N at generate.cpp:22016,
# :22644-22648, :24174-24190, cross-conversation checkpoint borrow at :22497-22502, stable tool order at
# serve/frontend.py:583-587), and its _system_turn_end multi-system-turn fix + atomic batch warm_start have
# no landing site (this serve/ has no warm_start / _system_turn_end; the engine's INFO carries no
# shared_prefix_mib / prefix_at keys, generate.cpp:14139-14146).  So this script CONFIRMS the audit on
# hardware: batch-mtp ON vs OFF must give the same greedy tokens (speculative decoding is verified: exact),
# and the pinned shared prefix must survive an unrelated query (the use case PR 545 automates).
# Base: saguaro/dev (no task commits touch code).  ONE build serves both arms: the switch is the engine's
# own existing SAGUARO_BATCH_MTP env (default off), so OFF is base's behaviour by construction.
#
# NEVER run this on a worktree box: check/prefix/ab load a model on a card.  This run tested dry mode only.
#
#   run.sh check  BIN CONFIG      exactness: batch-mtp OFF vs ON (SAGUARO_BATCH_MTP=1), two concurrent BGEN
#                                 requests on one shared prompt, greedy tokens must be identical
#   run.sh prefix BIN CONFIG      reuse: two sibling GENs over one shared prefix - the first pins it
#                                 (pin=P), the second must RESUME at P (the pinned prefix is reused)
#   run.sh ab     BIN CONFIG      speed: the check's two arms, per-request decode tok/s + wall time
#   run.sh build                  tools/build.py into a NEW dir (BACKEND=cuda|hip, ARCH)
#   run.sh dry   check|prefix|ab BIN CONFIG   print every command; run nothing
#
#   BIN       the saguaro-qfn engine binary (build mode below builds it: <dir>/qfn/saguaro-qfn)
#   CONFIG    the production config JSON, READ-ONLY.  Its "args" carry the model/mtp/spec/kv settings; this
#             script drops what it replaces (--serve --batch --slots --batch-mtp --batch-groups --ids
#             --tokens --tokens-file --session-dir) and passes the rest through.  Its "env" is NOT applied
#             (production env may point at install paths): pass what a run needs via ENVS.
#   PROMPT_TOK / PROMPT_FILE   the prompt's token ids (commas or whitespace on the command line, or one line
#                              of ids in the file).  check/ab: both slots read this prompt (SUF0/SUF1 extend
#                                 it per slot); prefix: the first PREFIX tokens are the shared prefix.
#   MAXNEW    check/ab: tokens per request (default 32); prefix always asks 1
#   SUF0/SUF1 check/ab: extra token ids appended to the prompt for slot 0 / slot 1 (space-separated;
#             default: none - both slots read the identical prompt)
#   PREFIX    prefix mode: the shared prefix's length in tokens (default 256; must be < len(PROMPT)-1)
#   GPUS      the engine's --gpus (default 0: ONE GPU - batch-mtp refuses a layer split whose stages share
#             a GPU, so single-card is the arm that measures)
#   READY_TIMEOUT / REQ_TIMEOUT  seconds: the engine's READY line (model load; default 900) / every
#             request's last line (default 300)
#   BACKEND/ARCH  build mode: cuda (default) or hip (tools/build.py --backend); the arch list
#             (75 on a T4, 61 on a P40 - Pascal needs a CUDA 12.x toolkit; gfx1201 on the 9070 XT)
#   ENVS      extra KEY=VALUE pairs (space-separated) for every engine run
#   PYTHON    python interpreter (default /opt/llm/saguaro/.venv/bin/python, falling back to python3)
#   OUT       output dir (default: <this script's dir>/out)
#   INSTALL   the install root the config's relative paths resolve against (default: the config's absolute
#             "cwd", else the caller's directory)
#
# host classes (PLAN's 12-07 rule - which the change touches; the audit changes none, and the feature it
# audits is the engine's existing --batch-mtp):
#   T4 sm_75 (CUDA):        APPLIES.  build BACKEND=cuda ARCH=75; check + prefix + ab on one T4 (--gpus 0).
#   RX 9070 XT gfx1201 (HIP): APPLIES - the same sources compile for HIP; build BACKEND=hip ARCH=gfx1201;
#                           check + prefix + ab as above (the survey's P8 card check names this card).
#   P40 sm_61 (CUDA):       APPLIES to a single-P40 QFN build (build BACKEND=cuda ARCH=61; needs a CUDA
#                           12.x toolkit - tools/build.py refuses CUDA 13 for Pascal with the reason).
#   Mac Metal:              NOT APPLICABLE - the engine's own gate: "the Mac build's batch slots draft
#                           nothing (one row a slot a window)" (generate.cpp:6301-6304), so --batch-mtp is
#                           off on Metal and there is nothing to grade here.
#
# print-out per class (grade POS/NEU/NEG into plans/q1/PORT-RESULTS.md):
#   check:  EXACTNESS - the two arms' greedy tokens identical per slot (batch-mtp is verified speculative
#           decoding: a draft the target rejects never reaches the output, so ON must equal OFF token for
#           token; any difference is a failure, exit 2).  Plus the ON arm's "--batch-mtp: N slot drafters"
#           line (the feature armed) and the engine's own "--batch-mtp is off: <why>" line if it did not.
#   prefix: REUSE - the sibling GEN's RESUME figure >= PREFIX (the pinned shared prefix is reused).  A
#           smaller figure means the pin did not hold: the engine says why ("pin=... ignored"), and
#           --prompt-cache must be 3 or more.
#   ab:     SPEED on vs off - per-request decode tok/s (BDONE's ms) and the run's wall time, ON beside OFF.
#
# safety: reads CONFIG (and the model/pack it names) and writes only under OUT; the engine runs under --serve
# as this script's child (never touches the production install, never kills a process that is not its own).
set -u -o pipefail

(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4) )) \
  || { echo "needs bash >= 4.4 (empty-array expansion under set -u)" >&2; exit 1; }

usage() {
  cat >&2 <<'USAGE'
usage: run.sh check  BIN CONFIG     exactness: batch-mtp OFF vs ON, two concurrent BGEN, tokens identical
       run.sh prefix BIN CONFIG     reuse: two sibling GENs over one shared prefix, the second RESUMEs at P
       run.sh ab     BIN CONFIG     speed: the check's two arms, decode tok/s + wall time
       run.sh build                 tools/build.py into a NEW dir (BACKEND=cuda|hip, ARCH)
       run.sh dry   check|prefix|ab BIN CONFIG   print every command; run nothing
   the arguments and every knob (PROMPT_TOK, PROMPT_FILE, MAXNEW, SUF0, SUF1, PREFIX, GPUS, READY_TIMEOUT,
   REQ_TIMEOUT, BACKEND, ARCH, ENVS, PYTHON, OUT, INSTALL): read the file's header.
USAGE
}

die()  { echo "FAIL: $*" >&2; exit 1; }
warn() { echo "WARN: $*" >&2; }
say()  { printf '\n== %s ==\n' "$*"; }

MODE=${1:-}
DRY=0
case "$MODE" in check|prefix|ab|build|dry) shift ;; *) usage; exit 1 ;; esac

MAXNEW=${MAXNEW:-32}
PREFIX=${PREFIX:-256}
PROMPT_TOK=${PROMPT_TOK:-}
PROMPT_FILE=${PROMPT_FILE:-}
SUF0=${SUF0:-}
SUF1=${SUF1:-}
GPUS=${GPUS:-0}
READY_TIMEOUT=${READY_TIMEOUT:-900}
REQ_TIMEOUT=${REQ_TIMEOUT:-300}
BACKEND=${BACKEND:-cuda}
ARCH=${ARCH:-}
ENVS=${ENVS:-}
PYTHON=${PYTHON:-/opt/llm/saguaro/.venv/bin/python}
if [ -x "$PYTHON" ]; then :; else PYTHON=python3; fi
command -v "$PYTHON" >/dev/null 2>&1 || die "no python interpreter (tried $PYTHON and python3)"
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
OUT=${OUT:-$HERE/out}
INSTALL=${INSTALL:-}

abs() { "$PYTHON" -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"; }

BIN= CONFIG= DRYMODE=
case "$MODE" in
  build)
    : ;;
  dry)
    DRYMODE=${1:-check}
    case "$DRYMODE" in
      build)
        [ $# -eq 1 ] || { usage; exit 1; }
        ;;
      check|prefix|ab)
        [ $# -eq 3 ] || { usage; exit 1; }
        shift
        BIN=${1:-}
        CONFIG=${2:-}
        [[ -n $BIN && -n $CONFIG ]] || { usage; exit 1; }
        ;;
      *) usage; exit 1 ;;
    esac
    DRY=1
    MODE=$DRYMODE
    ;;
  *)
    [ $# -eq 2 ] || { usage; exit 1; }
    BIN=${1:-}
    CONFIG=${2:-}
    [[ -n $BIN && -n $CONFIG ]] || { usage; exit 1; }
    ;;
esac

[[ $MAXNEW =~ ^[0-9]+$ ]] && [ "$MAXNEW" -ge 1 ] || die "MAXNEW must be a positive integer (got '$MAXNEW')"
[[ $PREFIX =~ ^[0-9]+$ ]] && [ "$PREFIX" -ge 1 ] || die "PREFIX must be a positive integer (got '$PREFIX')"
[[ $READY_TIMEOUT =~ ^[0-9]+$ ]] && [ "$READY_TIMEOUT" -ge 1 ] || die "READY_TIMEOUT must be positive"
[[ $REQ_TIMEOUT =~ ^[0-9]+$ ]] && [ "$REQ_TIMEOUT" -ge 1 ] || die "REQ_TIMEOUT must be positive"
case "$BACKEND" in cuda|hip) ;; *) die "BACKEND must be cuda or hip (got '$BACKEND')" ;; esac
if [ "$MODE" != build ]; then
  if [ -n "$PROMPT_TOK" ] && [ -n "$PROMPT_FILE" ]; then
    die "give PROMPT_TOK or PROMPT_FILE, not both"
  fi
  if [ -z "$PROMPT_TOK" ] && [ -z "$PROMPT_FILE" ]; then
    die "$MODE needs PROMPT_TOK or PROMPT_FILE (the prompt's token ids)"
  fi
fi

OUT=$(abs "$OUT")

if [ "$MODE" != build ]; then
  BIN=$(abs "$BIN")
  CONFIG=$(abs "$CONFIG")
fi

# ---- the config: read-only; its args filtered, the request plan built --------------------------------------------
if [ "$MODE" != build ]; then
  [ -f "$CONFIG" ] || die "no config at $CONFIG"
  CFG_INSTALL=$("$PYTHON" - "$CONFIG" <<'PY'
import json, os, sys
cfg = json.load(open(sys.argv[1]))
cwd = cfg.get("cwd") or ""
print(os.environ.get("INSTALL") or (cwd if os.path.isabs(cwd) else "") or ".")
PY
  ) || die "could not parse the config $CONFIG"

  [ -n "$INSTALL" ] || INSTALL=$CFG_INSTALL
  case "$INSTALL" in /*) : ;; *) INSTALL=$(abs "$INSTALL") ;; esac

  # the engine's args: the config's, minus what this script replaces, plus --serve --gpus (--batch for check/ab)
  RUN_ARGS_JSON=$("$PYTHON" - "$CONFIG" "$GPUS" "$MODE" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
gpus, mode = sys.argv[2], sys.argv[3]
args = list(cfg.get("args") or [])
DROP_VALUE = {"--batch", "--slots", "--ids", "--tokens", "--tokens-file", "--session-dir"}
DROP_FLAG = {"--serve", "--batch-mtp", "--batch-groups"}
kept, i = [], 0
while i < len(args):
    a = args[i]
    if a in DROP_VALUE:
        i += 2
        continue
    if a in DROP_FLAG:
        i += 1
        continue
    kept.append(a)
    i += 1
kept += ["--gpus", gpus]
if mode in ("check", "ab"):
    kept += ["--batch", "2"]
print(json.dumps(kept))
PY
  ) || die "could not filter the config's args"

  # the request spec: the prompt (ids), per-slot suffixes, the per-request plan
  REQ=$("$PYTHON" - "$MODE" "$MAXNEW" "$PREFIX" "$PROMPT_TOK" "$PROMPT_FILE" "$SUF0" "$SUF1" <<'PY'
import json, sys
mode, maxnew, prefix = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
tok, file, suf0, suf1 = sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7]
def ids(s):
    return [int(t) for t in s.replace(",", " ").split()]
prompt = ids(tok) if tok else ids(open(file).read()) if file else []
if not prompt:
    sys.exit("the prompt has no token ids")
if mode == "prefix":
    if prefix >= len(prompt) - 1:
        sys.exit(f"PREFIX {prefix} must be below the prompt's end ({len(prompt) - 1}); give a longer prompt")
    # two sibling requests over one shared prefix: the first pins it (pin=PREFIX), the second shares it.
    # The second must RESUME at PREFIX - the pinned prefix is what PR 545's auto-prefix automates.
    plan = [
        {"pin": prefix, "ids": prompt[:prefix] + prompt[prefix:prefix + 16]},
        {"ids": prompt[:prefix] + prompt[prefix + 16:prefix + 32]},
    ]
    print(json.dumps({"mode": mode, "max_new": 1, "gens": plan}))
else:
    reqs = [{"slot": 0, "max_new": maxnew, "ids": prompt + ids(suf0)},
            {"slot": 1, "max_new": maxnew, "ids": prompt + ids(suf1)}]
    print(json.dumps({"mode": mode, "requests": reqs}))
PY
  ) || die "could not build the request spec"
fi

# ---- the driver: one engine run under --serve; the spec file as argv, the result JSON on stdout --------------------
driver_py() {
  "$PYTHON" - "$BIN" "$READY_TIMEOUT" "$REQ_TIMEOUT" "$1" "$2" <<'PY'
import json, os, queue, subprocess, sys, threading, time

bin_path, ready_timeout, req_timeout = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
spec = json.load(open(sys.argv[4]))
errlog = sys.argv[5]
args = json.loads(os.environ["QFN_RUN_ARGS"])
env = dict(os.environ)
for kv in os.environ.get("QFN_RUN_ENVS", "").split():
    k, _, v = kv.partition("=")
    if k:
        env[k] = v

# the engine's stderr goes straight to the log file the manager reads (and the --batch-mtp verdict is grepped
# from): an unread PIPE would both hide it and, past its buffer, block the engine on a long run.
errf = open(errlog, "w")
proc = subprocess.Popen([bin_path, "--serve", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=errf, text=True, bufsize=1, env=env, cwd=os.environ["QFN_INSTALL"])
lines = queue.Queue()

def reader():
    try:
        for line in proc.stdout:
            lines.put(line.rstrip("\n"))
    finally:
        lines.put(None)

threading.Thread(target=reader, daemon=True).start()

def read_until(pred, timeout, what):
    buf, t0 = [], time.monotonic()
    while True:
        left = timeout - (time.monotonic() - t0)
        if left <= 0:
            raise SystemExit(f"FAIL: {what}: no answer within {timeout:.0f} s; saw {buf[-8:]}")
        try:
            line = lines.get(timeout=min(left, 1.0))
        except queue.Empty:
            continue
        if line is None:
            raise SystemExit(f"FAIL: {what}: the engine ended (exit {proc.poll()}); see the stderr log")
        if line.startswith("ERR"):
            raise SystemExit(f"FAIL: {what}: the engine said {line!r}")
        buf.append(line)
        if pred(line):
            return buf

try:
    read_until(lambda l: l.startswith("READY "), ready_timeout, "READY")
    result = {"ok": True}
    if spec["mode"] == "prefix":
        resumes = []
        for gi, g in enumerate(spec["gens"]):
            keys = " temperature=0" + (f" pin={g['pin']}" if g.get("pin") else "")
            proc.stdin.write(f"GEN {spec['max_new']}{keys} {','.join(str(t) for t in g['ids'])}\n")
            proc.stdin.flush()
            buf = read_until(lambda l: l.startswith("DONE"), req_timeout, f"GEN {gi}")
            resume, toks = 0, []
            for l in buf:
                if l.startswith("RESUME "):
                    resume = int(l.split()[1])
                elif l.startswith("T "):
                    toks.append(int(l.split()[1]))
                elif "pin=" in l and "ignored" in l:
                    print(f"NOTE: the engine ignored the pin: {l}", flush=True)
            resumes.append(resume)
            result.setdefault("gens", []).append({"resume": resume, "tokens": toks})
        result["resumes"] = resumes
    else:
        slots = {r["slot"]: {"first": None, "tokens": [], "bdone_ms": None} for r in spec["requests"]}
        # the slot-less T line (a request's first token) arrives in admission order - the engine takes control
        # lines one request at a time - so it goes to the first request, in send order, still without its first.
        req_order = [r["slot"] for r in spec["requests"]]
        for r in spec["requests"]:
            proc.stdin.write(f"BGEN {r['slot']} {r['max_new']} temperature=0 "
                             f"{','.join(str(t) for t in r['ids'])}\n")
            proc.stdin.flush()
        t0 = time.monotonic()
        pending = set(slots)
        while pending:
            try:
                line = lines.get(timeout=req_timeout)
            except queue.Empty:
                raise SystemExit(f"FAIL: no answer within {req_timeout:.0f} s with slots {sorted(pending)} open")
            if line is None:
                raise SystemExit(f"FAIL: the engine ended with slots {sorted(pending)} open; see the stderr log")
            if line.startswith("ERR"):
                raise SystemExit(f"FAIL: the engine said {line!r}")
            f = line.split()
            if line.startswith("T ") and len(f) == 2:
                for s in req_order:
                    if slots[s]["first"] is None:
                        slots[s]["first"] = int(f[1])
                        break
            elif line.startswith("BT ") and len(f) == 3:
                s = int(f[1])
                if s in slots:
                    slots[s]["tokens"].append(int(f[2]))
            elif line.startswith("BDONE ") and len(f) >= 2:
                s = int(f[1])
                if s in slots:
                    slots[s]["bdone_ms"] = float(f[4]) if len(f) > 4 else None
                    pending.discard(s)
            elif line.startswith("RESUME "):
                result.setdefault("resumes", []).append(int(f[1]))
        result["wall_s"] = time.monotonic() - t0
        result["slots"] = {str(s): {"tokens": ([slots[s]["first"]] if slots[s]["first"] is not None else [])
                                    + slots[s]["tokens"],
                                    "bdone_ms": slots[s]["bdone_ms"]} for s in slots}
    print(json.dumps(result))
finally:
    try:
        proc.stdin.write("QUIT\n")
        proc.stdin.flush()
    except OSError:
        pass
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    for p in (proc.stdin, errf):   # close before interpreter exit: a dead engine's stdin pipe must not
        try:                         # flush at GC (a BrokenPipeError warning); errf is the engine's stderr log.
            p.close()                # proc.stdout stays: the reader thread owns it (a daemon, gone at exit).
        except OSError:
            pass
PY
}

run_driver() {   # run_driver SPEC_FILE RESULT_FILE ARM
  local spec result arm env_str errlog
  spec=$1 result=$2 arm=$3
  env_str=""
  errlog=${result%.json}.err
  [ "$arm" = on ] && env_str="SAGUARO_BATCH_MTP=1 "
  env_str+="${ENVS[*]:-}"
  QFN_RUN_ARGS=$RUN_ARGS_JSON QFN_RUN_ENVS=$env_str QFN_INSTALL=$INSTALL \
    driver_py "$spec" "$errlog" > "$result" 2> "${errlog}.drv" \
    || { echo "the $arm arm's driver errored (its stderr):" >&2; cat "${errlog}.drv" >&2
         echo "the engine's last stderr lines:" >&2; tail -5 "$errlog" >&2; return 1; }
}

engine_cmd() {   # engine_cmd ARM -> the command line, for dry mode
  local arm=$1 a
  printf '%s' "$BIN --serve"
  for a in $("$PYTHON" -c 'import json, sys; [print(x) for x in json.loads(sys.argv[1])]' "$RUN_ARGS_JSON"); do
    printf ' %q' "$a"
  done
  printf '   # arm %s%s\n' "$arm" "$([ "$arm" = on ] && [ "$MODE" != prefix ] && echo ', SAGUARO_BATCH_MTP=1')"
}

# ---- the modes ----------------------------------------------------------------------------------------------------
case "$MODE" in
  build)
    say "build ($BACKEND, ARCH=${ARCH:-default}) into $OUT/build-$BACKEND"
    build_cmd=("$PYTHON" tools/build.py "$OUT/build-$BACKEND" --backend "$BACKEND")
    [ -n "$ARCH" ] && build_cmd+=(--arch "$ARCH")
    if [ "$DRY" = 1 ]; then
      printf 'nice -n 19 '
      printf '%q ' "${build_cmd[@]}"
      printf '\n'
    else
      ( cd "$ROOT" && nice -n 19 "${build_cmd[@]}" ) || die "build failed"
      echo "built: $OUT/build-$BACKEND/qfn/saguaro-qfn"
    fi
    ;;
  prefix)
    say "prefix: pin=$PREFIX, two sibling GENs over the one shared prefix"
    if [ "$DRY" = 1 ]; then
      engine_cmd off
    else
      mkdir -p "$OUT"
      printf '%s\n' "$REQ" > "$OUT/prefix.req.json"
      run_driver "$OUT/prefix.req.json" "$OUT/prefix.json" off || die "the prefix run failed"
      "$PYTHON" - "$OUT/prefix.json" "$PREFIX" <<'PY' || exit 2
import json, sys
r, prefix = json.load(open(sys.argv[1])), int(sys.argv[2])
resumes = r.get("resumes", [])
if len(resumes) < 2:
    sys.exit(f"FAIL: the run reported {len(resumes)} RESUME lines, expected 2")
print(f"  GEN 1 (pin={prefix}, first sibling):  RESUME {resumes[0]}")
print(f"  GEN 2 (sibling, shared prefix):       RESUME {resumes[1]}")
if resumes[1] >= prefix:
    print(f"REUSE: the pinned shared prefix is reused by the sibling - RESUME {resumes[1]} >= {prefix}")
else:
    sys.exit(f"FAIL: GEN 2 resumed at {resumes[1]}, the pin's {prefix} - the pinned prefix was not reused "
             "(the engine says why above; --prompt-cache must be 3 or more)")
PY
    fi
    ;;
  check|ab)
    kind=$MODE
    for arm in off on; do
      say "$kind arm: SAGUARO_BATCH_MTP=$([ $arm = on ] && echo 1 || echo unset)"
      if [ "$DRY" = 1 ]; then
        engine_cmd "$arm"
        continue
      fi
      mkdir -p "$OUT"
      printf '%s\n' "$REQ" > "$OUT/${kind}_${arm}.req.json"
      run_driver "$OUT/${kind}_${arm}.req.json" "$OUT/${kind}_${arm}.json" "$arm" \
        || die "the $arm arm's run failed"
      if [ "$kind" = ab ]; then
        "$PYTHON" - "$OUT/${kind}_${arm}.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
print(f"  wall {r['wall_s']:.1f} s")
for s in sorted(r["slots"], key=int):
    d = r["slots"][s]
    n, ms = len(d["tokens"]), d["bdone_ms"]
    rate = f"{(n - 1) / (ms / 1000.0):.1f} tok/s" if ms and n > 1 else "?"
    print(f"  slot {s}: {n} tokens in {ms:.0f} ms -> {rate}" if ms else f"  slot {s}: {n} tokens")
PY
      fi
      # surface the engine's own verdicts on the batch-mtp arm
      grep -H -- "--batch-mtp" "$OUT/${kind}_${arm}.err" 2>/dev/null | head -3 || true
    done
    if [ "$DRY" != 1 ]; then
      say "$kind verdict"
      "$PYTHON" - "$OUT/${kind}_off.json" "$OUT/${kind}_on.json" "$kind" <<'PY' || exit 2
import json, sys
off, on, kind = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
bad = 0
for s in sorted(off["slots"], key=int):
    a, b = off["slots"][s]["tokens"], on["slots"][s].get("tokens", [])
    same = a == b
    print(f"  slot {s}: OFF {len(a)} tokens, ON {len(b)} tokens - {'identical' if same else 'DIFFER'}")
    if not same:
        bad += 1
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                print(f"    first difference at token {i}: {x} != {y}")
                break
if kind == "check":
    if bad:
        sys.exit(f"FAIL: EXACTNESS - {bad} slot(s) differ: batch-mtp must preserve the greedy tokens")
    print("EXACTNESS: batch-mtp ON gives the same greedy tokens as OFF - exact (the audit's premise holds)")
else:
    print("SPEED: grade the ON arm's tok/s beside OFF above (POS/NEU/NEG into plans/q1/PORT-RESULTS.md)")
PY
    fi
    ;;
esac

if [ "$DRY" != 1 ]; then
  say "done - logs under $OUT"
fi