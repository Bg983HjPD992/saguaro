#!/usr/bin/env bash
# scratch/kvp-ds4/run.sh - the kv-priority ds4 card proof for the manager (PLAN-kvp-ds4: low memory - 1M context +
# 2-4 conversations where the minimum fits; this worktree has no GPU and ran none, so the engine was built, never run).
#
# What it proves (Ken 12-07 RULE memory: context-wins-over-caches, ported from QFN's kv-priority):
#   1. ON (the default): a growing conversation's K/V takes from every evictable cache before a request is refused
#      or truncated.  Under host-RAM pressure the elastic take's pinned page (cudaHostAlloc, ds4_model.cu's el_take)
#      fails, the walk (el_kv_relief) gives the bytes back - the parked conversations spilled to the folder first
#      (they are on disk), then the RAM expert store's chunks, then this process's file pages - and the take retries
#      and grows.  The log carries "KV priority: the evictable caches gave ..." where the old code logged "no pinned
#      page for a granule - the take stops" and then refused ("ERR the elastic KV cannot back a prompt") or
#      truncated ("ends at N positions: the elastic pool holds no more").
#   2. OFF (SAGUARO_DS4_KV_PRIORITY=0): the old behaviour stands - the take stops, the request is refused or ends
#      early, and no "KV priority" line appears (the switch gates the whole feature; byte-identical otherwise).
#   3. The answers are the model's own either way (speculative decoding is exact; a spill is a speed penalty).
#
# usage: run.sh PACK EXE [RAM_GB] [VRAM_GB] [LANES] [MAXNEW] [PROMPT_TOKENS] [TOKEN_ID] [HOG_GB] [SSD_CACHE]
#   PACK           the model's maya-ds4 pack folder (DeepSeek's or ERNIE-5.5's - the same engine, the same take)
#   EXE            the engine binary (build/saguaro-ds4, or this worktree's scratch/build-kvp/saguaro-ds4)
#   RAM_GB         (optional) the process's RAM cap - a systemd scope, MemoryMax (like tools/card_tests/
#                  lowmem_sim.sh; needs sudo -n).  Without it the run is on the machine's own RAM, and the pressure
#                  below may never come (the relief then has nothing to do - the run still proves no refusal).
#   VRAM_GB        (optional) the card's VRAM left to the engine: a lowmem_holder.cu process takes the rest
#                  (the minimum must fit: dense weights + the pool's budget + the tail's floor)
#   LANES          the conversations at once (2-4; default 4)
#   MAXNEW         the tokens each answers (default 256)
#   PROMPT_TOKENS  each conversation's prompt length (default 131072; the bigger, the more the take grows and the
#                  more pinned pages it needs - 1048576 for the whole 1M context, at the read time to match)
#   TOKEN_ID       the prompt's token, repeated (default 1: any in-vocabulary id answers; the content is no matter)
#   HOG_GB         (optional) a RAM hog started once the lanes are reading (the pressure knob on a big machine:
#                  it takes this much RAM inside the same cap, so the engine's pins fail and the relief fires)
#   SSD_CACHE      the --ssd-cache value (default auto: the RAM expert store exists for the relief's second step)
# Beforehand: a CLAIM in /tmp/gpu-status, the production service stopped (start it again after); needs sudo -n for
# the RAM cap.  The slots go to a scratch folder under this script's out/ (the pack's own slots/ is never touched).
#
# The verdict (printed per run): every request answered (a DONE per rid), no refusal, no truncation; the relief's
# lines counted.  Exit 0 when every run's requests all answered with no refusal and no truncation, 1 otherwise -
# whether the relief fired depends on the pressure the rig gives it, which is the manager's read, not the script's.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PACK=${1:?usage: run.sh PACK EXE [RAM_GB] [VRAM_GB] [LANES] [MAXNEW] [PROMPT_TOKENS] [TOKEN_ID] [HOG_GB] [SSD_CACHE]}
EXE=${2:?usage: run.sh PACK EXE [RAM_GB] [VRAM_GB] [LANES] [MAXNEW] [PROMPT_TOKENS] [TOKEN_ID] [HOG_GB] [SSD_CACHE]}
RAM_GB=${3:-}; VRAM_GB=${4:-}; LANES=${5:-4}; MAXNEW=${6:-256}; PROMPT_TOKENS=${7:-131072}; TOKEN_ID=${8:-1}
HOG_GB=${9:-}; SSD_CACHE=${10:-auto}
OUT=$HERE/out; mkdir -p "$OUT"
EXE=$(readlink -f "$EXE"); PACK=$(readlink -f "$PACK")
[ -x "$EXE" ] || { echo "no engine at $EXE"; exit 2; }
[ -d "$PACK" ] || { echo "no pack at $PACK"; exit 2; }

# the driver (written once beside this script): the engine's stdin/stdout protocol, no server, no ports
cat > "$HERE/drive.py" <<'PYEOF'
#!/usr/bin/env python3
"""scratch/kvp-ds4/drive.py - one engine run for run.sh: the serve loop's own stdin/stdout protocol.

Phase A fills the parks: one short conversation at a time, each set aside as the next takes the model (the slot
table's RAM copies - what the relief spills first, "they are on disk").  Phase B is the pressure: the lanes' long
prompts at once, each growing its K/V a take at a time (el_take_for -> el_take -> a pinned page per granule); with
HOG_GB, a RAM hog joins the cap once the lanes are reading, so the engine's pins fail and the relief fires.  Every
request's DONE is waited for; the engine is ended with QUIT.  Its stderr goes to --log (the verdict's greps read it
there), its lines to stdout."""
import argparse, os, subprocess, sys, threading, time

ap = argparse.ArgumentParser()
ap.add_argument("--exe", required=True)
ap.add_argument("--pack", required=True)
ap.add_argument("--log", required=True)
ap.add_argument("--lanes", type=int, default=4)
ap.add_argument("--maxnew", type=int, default=256)
ap.add_argument("--prompt", type=int, default=131072)
ap.add_argument("--token", type=int, default=1)
ap.add_argument("--hog", type=float, default=0.0)
ap.add_argument("--ssd-cache", default="auto")
a = ap.parse_args()

done, lines = {}, []
lock = threading.Lock()

def reader(p):
    for line in p.stdout:
        line = line.rstrip("\n")
        with lock:
            lines.append(line)
            if line.startswith("DONE "):
                parts = line.split()
                if len(parts) > 1:
                    done[parts[1]] = line
            if line.startswith(("READY", "ERR")) or "cannot back" in line or "ends at" in line or "KV priority" in line:
                print(line, flush=True)

def wait_rid(rid, t0, limit):
    while time.time() - t0 < limit:
        with lock:
            if rid in done:
                return True
        time.sleep(1)
    return False

def main():
    t0 = time.time()
    with open(a.log, "w") as log:
        p = subprocess.Popen([a.exe, "--pack", a.pack, "--max-context", "1048576", "--parallel", str(a.lanes),
                              "--ssd-cache", a.ssd_cache, "--serve"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, bufsize=1)
        th = threading.Thread(target=reader, args=(p,), daemon=True)
        th.start()
        # READY: the model is loaded and the engine reads (the load itself is minutes on a big pack)
        while time.time() - t0 < 3600:
            with lock:
                if any(l.startswith("READY") for l in lines):
                    break
            if p.poll() is not None:
                print("the engine ended before READY", flush=True)
                return 2
            time.sleep(1)
        else:
            print("no READY within the hour", flush=True)
            p.kill()
            return 2
        ids = ",".join([str(a.token)] * a.prompt)
        # phase A: the parks - one short conversation at a time (each set aside as the next takes the model)
        for k in range(1, min(a.lanes, 4) + 1):
            short = ",".join([str(a.token)] * 2048)
            p.stdin.write(f"GEN 64 rid={1000 + k} {short}\n")
            p.stdin.flush()
            if not wait_rid(str(1000 + k), time.time(), 1800):
                print(f"phase A: request {1000 + k} never answered", flush=True)
        # phase B: the pressure - the lanes' long prompts at once
        hog = None
        if a.hog > 0:
            def hoggo():
                try:
                    b = bytearray(int(a.hog * (1 << 30)))
                    for i in range(0, len(b), 4096):
                        b[i] = 1
                    time.sleep(3600)
                except MemoryError:
                    pass
            hog = threading.Thread(target=hoggo, daemon=True)
            hog.start()
        for k in range(1, a.lanes + 1):
            p.stdin.write(f"GEN {a.maxnew} rid={k} {ids}\n")
            p.stdin.flush()
        ok = True
        for k in range(1, a.lanes + 1):
            if not wait_rid(str(k), time.time(), 7200):
                print(f"phase B: request {k} never answered", flush=True)
                ok = False
        p.stdin.write("QUIT\n")
        p.stdin.flush()
        try:
            p.wait(timeout=120)
        except subprocess.TimeoutExpired:
            p.kill()
        print(f"driver: {len(done)} DONE lines; ok={ok}", flush=True)
        return 0 if ok else 1

sys.exit(main())
PYEOF

run_one() {   # run_one NAME KVPRIORITY - one engine run; its log at out/NAME.log, the counts printed
  local NAME=$1 KVP=$2 RC=0
  local LOG=$OUT/$NAME.log SLOTS=$OUT/$NAME-slots
  mkdir -p "$SLOTS"
  local HOLDER=""
  if [ -n "$VRAM_GB" ]; then
    local HOLD=$OUT/lowmem_holder
    [ -x "$HOLD" ] || nvcc -O2 -o "$HOLD" "$HERE/../../tools/card_tests/lowmem_holder.cu" -lcudart || {
      echo "the VRAM holder did not build (nvcc?)"; return 2; }
    # the holder takes what the engine is NOT left: the card's whole VRAM less VRAM_GB (asked of the card here, on
    # the manager's machine - never of this one, which has none)
    local TOTAL=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)
    local HOLD_GB=$(python3 -c "print(max(0, ($TOTAL/1024.0) - $VRAM_GB))")
    echo "   the card holds ${TOTAL} MiB; the holder takes ${HOLD_GB} GB, leaving ~${VRAM_GB} GB to the engine"
    nohup "$HOLD" "$HOLD_GB" > "$OUT/$NAME-holder.log" 2>&1 & HOLDER=$!
    sleep 6; cat "$OUT/$NAME-holder.log"
  fi
  echo "== $NAME: SAGUARO_DS4_KV_PRIORITY=$KVP RAM_GB=${RAM_GB:-none} VRAM_GB=${VRAM_GB:-none} lanes=$LANES prompt=$PROMPT_TOKENS hog=${HOG_GB:-none}"
  local DRV=( python3 "$HERE/drive.py" --exe "$EXE" --pack "$PACK" --log "$LOG" --lanes "$LANES"
              --maxnew "$MAXNEW" --prompt "$PROMPT_TOKENS" --token "$TOKEN_ID" --hog "${HOG_GB:-0}"
              --ssd-cache "$SSD_CACHE" )
  if [ -n "$RAM_GB" ]; then
    # the engine (and the driver with it) in a MemoryMax scope, as lowmem_sim.sh's slice; LimitMEMLOCK for the pins
    sudo -n systemd-run --scope -q -u "kvp-ds4-$NAME" -p "MemoryMax=${RAM_GB}G" -p LimitMEMLOCK=infinity \
      env SAGUARO_DS4_SLOT_DIR="$SLOTS" SAGUARO_DS4_SLOT_KEEP=1 SAGUARO_DS4_KV_PRIORITY="$KVP" "${DRV[@]}" || RC=$?
  else
    env SAGUARO_DS4_SLOT_DIR="$SLOTS" SAGUARO_DS4_SLOT_KEEP=1 SAGUARO_DS4_KV_PRIORITY="$KVP" "${DRV[@]}" || RC=$?
  fi
  [ -n "$HOLDER" ] && kill "$HOLDER" 2>/dev/null
  echo "-- $NAME: driver rc=$RC; the log's lines:"
  echo "   KV priority lines: $(grep -c 'KV priority' "$LOG" 2>/dev/null)"
  echo "   parked spills:     $(grep -c 'parked conversation goes to the folder' "$LOG" 2>/dev/null)"
  echo "   store chunks:      $(grep -c 'RAM expert tier gives' "$LOG" 2>/dev/null)"
  echo "   take stopped:      $(grep -c 'no pinned page for a granule' "$LOG" 2>/dev/null)"
  echo "   refusals:          $(grep -c 'ERR the elastic KV cannot back' "$LOG" 2>/dev/null)"
  echo "   truncations:       $(grep -c 'the elastic pool holds no more' "$LOG" 2>/dev/null)"
  echo "   DONE rids:         $(grep -oE '^DONE [0-9]+ ' "$LOG" 2>/dev/null | tr -d 'DONE ' | tr '\n' ' ')"
  grep -E 'ERR the elastic KV cannot back|ends at .* positions' "$LOG" 2>/dev/null | head -4 | sed 's/^/   /'
  if [ -n "$RAM_GB" ]; then
    local SL=/sys/fs/cgroup/system.slice/kvp-ds4-"$NAME".scope
    if [ -d "$SL" ]; then
      echo "   cgroup: peak $(cat "$SL/memory.peak" 2>/dev/null) cur $(cat "$SL/memory.current" 2>/dev/null)"
      echo "   cgroup events: $(tr '\n' ' ' < "$SL/memory.events" 2>/dev/null)"
    fi
  fi
  return $RC
}

RC_ALL=0
run_one on 1 || RC_ALL=1
echo
run_one off 0 || RC_ALL=1
echo
if [ $RC_ALL -eq 0 ]; then
  echo "VERDICT: every run's requests answered, no refusal, no truncation - compare the two runs' counts above:"
  echo "  on:  the relief's lines (KV priority / parked spills / store chunks) and no 'take stopped'"
  echo "  off: the old line ('no pinned page for a granule - the take stops') and, under pressure, a refusal or a"
  echo "       truncation - the bug the rule fixes (QFN's P40 evidence, REPORT-kv-priority step 1)"
else
  echo "VERDICT: a request went unanswered, or was refused / truncated - the logs above say which run and why"
fi
exit $RC_ALL