#!/usr/bin/env bash
# scratch/port-maya-630/run.sh - the manager's card script for the GLM route-in-one-pass port
# (upstream PR #630 / 958e69623, top-10 item 6 of REPORT-up-maya-1207: moe_route_one_kernel, SAGUARO_GLM_ROUTE_ONE,
# on by default as upstream, =0: moe_route_kernel - the decode's plain route in one pass an expert, three block
# barriers instead of nine, the same plan and request bit for bit).
#
# ONE build serves both arms: the switch is an env (the test config's "env" block carries SAGUARO_GLM_ROUTE_ONE),
# and the OFF arm (=0) is base's moe_route_kernel by construction.
#
# HOST CLASSES this port touches (PLAN-port-maya-630.md, the 12-07 rule):
#   T4 sm_75 (4x)      - APPLIES, the served class: GLM-5.3-Flash is served on 4x T4 (docs/SPEEDS.md 17.3/364
#                        row; the GLM column is empty on every other machine).  Modes: test (the repo's own
#                        bitwise gate), ab (engine-level exactness + speed), prof (the route kernel's phases),
#                        build (ARCH=75).
#   RX 9070 XT gfx1201 - build only: GLM is not served there (docs/SPEEDS.md), so there is no exactness/speed
#                        to print; the build proves the new kernel compiles under ROCm's clang (the same .cu
#                        sources; tools/check_hip_compat.py rc 0, and the kernel's warp intrinsics
#                        __syncthreads_or/__any_sync/__ballot_sync/__shfl_sync are already used HIP-side in this
#                        tree).  Mode: build BUILD_KIND=hip BUILD_ARCH=gfx1201.
#   P40 sm_61          - build only: GLM is not served there either.  The new kernel adds no sm_70+ intrinsic
#                        (tools/check_pre75.py's offender list: none; moe_route_kernel itself already uses the
#                        _sync warp family).  Mode: build BUILD_KIND=cuda BUILD_ARCH=61 (a CUDA 12.x toolkit;
#                        CUDA 13 refuses sm_61).  The test target registers for any CUDA arch - test mode may
#                        run there too if a P40 build dir exists, but no card row is owed (the survey's S8:
#                        "#630/#960 GLM batch" is a T4 line).
#   Mac Metal          - NOT APPLICABLE: the port is CUDA/HIP sources only; the Metal engine does not compile
#                        moe_route_kernel.  Nothing to grade here.
#
# Per class the script prints: EXACTNESS (test mode: the repo's glm_route_one_test - 20000 random routes per
# affinity setting, 0 and 0.02, hashed plan/table/counter/request under both kernels, "the same bits"; ab mode:
# the greedy answers identical across every run of both arms - exit 2 falsifies the bit-identity claim) and
# SPEED on vs off (test mode: the route kernel's own back-to-back timing line, "a route X us
# (moe_route_kernel) -> Y us (one pass)"; ab mode: the DONE lines' decode tok/s per arm; prof mode: the route
# kernel's phase cycles per arm).  Verdicts: PASS exit 0, exactness falsified exit 2, anything else exit 1.
#
# Usage (env vars, the house card-script way):
#   MODE=test|ab|prof|build|dry \
#   BIN=<this branch's saguaro-glm> CFG=<the card's GLM config JSON> \
#   [PORT=8093] [OUT=scratch/port-maya-630/out] [REPEATS=2] [MAXNEW=128] [PROMPT_TOK=...] \
#   [BUILD_DIR=scratch/build-port-maya-630] [BUILD_KIND=cuda] [BUILD_ARCH=75] [JOBS=16] \
#   ./scratch/port-maya-630/run.sh
#
# test: ctest -R ^glm_route_one_test$ from BUILD_DIR (the repo's own bit-for-bit gate; the listing is
#       pre-checked first, because ctest exits 0 when it finds no tests and an unbuilt suite would pass
#       silently).  BUILD_DIR must be configured -DMAYA_BUILD_TESTS=ON -DMAYA_ENABLE_CUDA=ON (build mode does).
#       Needs the card.  No model, no config.
# ab:   per repetition (REPEATS, default 2) with the arms ALTERNATING (on = SAGUARO_GLM_ROUTE_ONE=1, the
#       default; off = =0), one engine start each on the card's config (its args kept - the only difference
#       between arms is the config env's switch; exe/log/slot-dir rewritten into a test copy, api_key dropped),
#       a short warm-up request, then two fixed greedy questions (temperature 0, MAXNEW tokens).  The greedy
#       answers must be identical across every run of both arms (exit 2 if any differs - the routes are bit for
#       bit, so the tokens cannot move); the per-arm decode tok/s come from the engine's own DONE lines.
# prof: one-shot (no server): BIN with the config's args (the script's own --tokens/--max-new/--greedy;
#       --serve, the sampler knobs and the prompt-cache writes dropped) + SAGUARO_GLM_ROUTE_ONE=<arm> +
#       SAGUARO_GLM_ROUTE_PROF=1 in the arm's env, PROMPT_TOK's tokens, MAXNEW tokens; the engine exits by
#       itself and prints the route kernel's phase cycles at exit ("glm route prof: ...") - one line per arm,
#       the route -24% figure measured on this card.  Needs PROMPT_TOK (comma or whitespace-separated ids).
# build: a fresh cmake configure + build into OUT/build-<kind>-<arch> (a build only - no GPU is used, no model
#       loaded): BUILD_KIND=cuda BUILD_ARCH=75 (or 61 with a CUDA 12.x toolkit) / BUILD_KIND=hip
#       BUILD_ARCH=gfx1201.  cuda builds maya (saguaro-glm) AND glm_route_one_test; hip builds maya only (the
#       test target is CUDA-only, like its siblings).
# dry:  prints every command the modes would run and runs nothing.
#
# What the switch covers (the engine's own gate, glm_fast.cu's moe_route): the plain decode route only -
# SAGUARO_GLM_ROUTE_RANK/_FAST on, no prediction (SAGUARO_GLM_PREFETCH_N), no lookahead (SAGUARO_GLM_AHEAD),
# no near misses (SAGUARO_GLM_ROUTE_LOG), no verify window's scratch claims, no provisional route (a pipelined
# window's tokens after its first, SAGUARO_GLM_WIN_PROV), no SAGUARO_GLM_RESIDENT_TOPK/_SKIP_W (Turbo) and a
# table.  A config carrying any of those (its "env") keeps those routes on moe_route_kernel and the ab arms
# then measure little - the script warns about each it finds in the config's env.  The batched verify-window
# routes (DFlash2's windows) keep moe_route_kernel by design.
#
# The production config JSON is read-only; everything written lands under OUT.  The production port (PROD_PORT,
# default 5812) and an occupied port are refused.  Needs: for ab, the GLM model set up (CFG), curl, a python
# (the install's .venv when present); for test/prof, the card itself.

set -eu
(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4) )) \
  || { echo "needs bash >= 4.4 (empty-array expansion under set -u)" >&2; exit 1; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
. tools/card_tests/health.sh

MODE=${MODE:?MODE=test|ab|prof|build|dry}
OUT=${OUT:-scratch/port-maya-630/out}
PORT=${PORT:-8093}
PROD_PORT=${PROD_PORT:-5812}
PYTHON=${PYTHON:-$([ -x /opt/llm/saguaro/.venv/bin/python ] && echo /opt/llm/saguaro/.venv/bin/python || echo python3)}
CFG=${CFG:-}
BIN=${BIN:-}
REPEATS=${REPEATS:-2}
MAXNEW=${MAXNEW:-128}
PROMPT_TOK=${PROMPT_TOK:-}
BUILD_DIR=${BUILD_DIR:-scratch/build-port-maya-630}
BUILD_KIND=${BUILD_KIND:-cuda}
BUILD_ARCH=${BUILD_ARCH:-75}
JOBS=${JOBS:-16}

case "$OUT" in ""|.|..) echo "OUT wants a dedicated folder, not '$OUT'"; exit 1 ;; esac
[ "$PORT" != "$PROD_PORT" ] || { echo "refusing the production port $PROD_PORT"; exit 1; }

port_pids() {
    ss -ltnp 2>/dev/null | grep ":$PORT " | grep -oE "pid=[0-9]+" | cut -d= -f2
    lsof -nP -t -i "TCP:$PORT" -s TCP:LISTEN 2>/dev/null
    true
}
SRV_PID=""
cleanup() {
    [ -n "$SRV_PID" ] && kill "$SRV_PID" 2>/dev/null
    for p in $(port_pids); do kill "$p" 2>/dev/null; done
    true
}
trap cleanup EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }

# the two fixed greedy questions (tools/card_tests/dflash_vs_mtp.py's pair)
Q1='Write a Python function `fizzbuzz(n)` that returns a list of the strings for 1..n (multiples of 3 -> "Fizz", of 5 -> "Buzz", of both -> "FizzBuzz"). Code only.'
Q2='In two sentences, what does a graphics card'"'"'s VRAM do, and why does a large language model care?'

# write a test copy of the card's config: exe -> $3, log -> $4, slot dir under $5, api_key dropped, and the
# arm's switch (+ any extra KEY=VALUE) into its "env".  The card's own args are kept: the arms differ in the
# switch and in nothing else.
write_test_config() {   # write_test_config <src cfg> <dst cfg> <exe> <engine log> <session dir> <extra env...>
    "$PYTHON" - "$@" <<'PY'
import json, sys
src, dst, exe, log, sess = sys.argv[1:6]
extra = dict(kv.split("=", 1) for kv in sys.argv[6:])
cfg = json.load(open(src, encoding="utf-8"))
cfg["exe"] = exe
cfg["log"] = log
cfg.pop("api_key", None)
env = cfg.setdefault("env", {})
slot = [k for k in env if k.endswith("_SLOT_DIR")]
for k in slot:
    env[k] = sess
if not slot:
    env["SAGUARO_GLM_SLOT_DIR"] = sess
env.update(extra)
json.dump(cfg, open(dst, "w", encoding="utf-8"), indent=1)
PY
}

# warn about a config env that keeps the routes off the one-pass kernel (the arms would measure little)
warn_blocked() {   # warn_blocked <cfg json>
    "$PYTHON" - "$1" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
env = cfg.get("env") or {}
BLOCK = {
    "SAGUARO_GLM_PREFETCH_N": "prediction on: the routes carry the next layer's router",
    "SAGUARO_GLM_AHEAD": "lookahead on: the routes carry later layers' routers",
    "SAGUARO_GLM_ROUTE_LOG": "near misses on: the routes log the next ranks",
    "SAGUARO_GLM_RESIDENT_TOPK": "Turbo: the route drops experts (the one-pass kernel has no drop logic)",
    "SAGUARO_GLM_RESIDENT_SKIP_W": "Turbo: the route drops experts (the one-pass kernel has no drop logic)",
    "SAGUARO_GLM_ROUTE_RANK": "rank selection off: the one-pass gate needs it",
    "SAGUARO_GLM_ROUTE_FAST": "the fast order off: the one-pass gate needs it",
}
for k, why in BLOCK.items():
    v = str(env.get(k, ""))
    if k in ("SAGUARO_GLM_PREFETCH_N", "SAGUARO_GLM_AHEAD", "SAGUARO_GLM_RESIDENT_TOPK") and v not in ("", "0"):
        print(f"WARN: the config's env sets {k}={v} - {why}; those routes keep moe_route_kernel")
    elif k in ("SAGUARO_GLM_ROUTE_LOG", "SAGUARO_GLM_RESIDENT_SKIP_W") and v not in ("", "0", "0.0"):
        print(f"WARN: the config's env sets {k}={v} - {why}; those routes keep moe_route_kernel")
    elif k in ("SAGUARO_GLM_ROUTE_RANK", "SAGUARO_GLM_ROUTE_FAST") and v in ("0",):
        print(f"WARN: the config's env sets {k}=0 - {why}; the one-pass never arms")
PY
}

ask_greedy() {
    "$PYTHON" - "$1" "$2" "$3" "$4" <<'PY'
import json, sys, urllib.request
port, prompt_file, max_new, model = sys.argv[1:5]
body = {"model": model, "temperature": 0, "max_tokens": int(max_new),
        "messages": [{"role": "user", "content": open(prompt_file, encoding="utf-8").read()}]}
req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                             data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=3600) as r:
    reply = json.loads(r.read())
ch = (reply.get("choices") or [{}])[0]
sys.stdout.write((ch.get("message") or {}).get("content") or "")
PY
}

model_id() {
    "$PYTHON" - "$1" <<'PY'
import json, sys, urllib.request
print(json.load(urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[1]}/v1/models"))["data"][0]["id"])
PY
}

wait_ready() {   # wait_ready <engine log>: poll /health until ready; fail on "failed" or a dead server
    local ELOG=$1 i st
    for i in $(seq 1 240); do
        st=$(health_status "$PORT")
        [ "$st" = ready ] && return 0
        [ "$st" = failed ] && fail "the model failed to load - /health says so; log tail: $(tail -5 "$ELOG" 2>/dev/null)"
        kill -0 "$SRV_PID" 2>/dev/null || fail "the server died while loading; see $OUT/serve.log"
        sleep 5
    done
    fail "no /health after 20 min"
}

stop_server() {
    kill "$SRV_PID" 2>/dev/null || true
    wait "$SRV_PID" 2>/dev/null || true
    SRV_PID=""
    local i
    for i in $(seq 1 60); do
        [ -z "$(port_pids)" ] && break
        sleep 1
    done
    [ -z "$(port_pids)" ] || fail "port $PORT stayed held - an engine child did not go"
}

# one engine run of one arm over the two questions; prints the two questions' decode tok/s (the engine's own
# DONE lines) and writes the answers to $OUT/ans_<arm>_<rep>_q<1|2>.txt
run_arm() {   # run_arm <arm: on|off> <rep>
    local ARM=$1 REP=$2
    local CFG_T=$OUT/config_${ARM}_${REP}.json ELOG=$OUT/engine_${ARM}_${REP}.log SESS=$OUT/sessions_${ARM}_${REP}
    mkdir -p "$SESS"
    write_test_config "$CFG" "$CFG_T" "$BIN" "$ELOG" "$SESS" "SAGUARO_GLM_ROUTE_ONE=$([ $ARM = on ] && echo 1 || echo 0)" \
        || fail "could not write the test config for $ARM rep $REP"
    [ -z "$(port_pids)" ] || fail "port $PORT is held by $(port_pids | tr '\n' ' ') - stop whatever is on it first"
    nohup "$PYTHON" -m serve.server --config "$CFG_T" --port "$PORT" >>"$OUT/serve.log" 2>&1 &
    SRV_PID=$!
    echo "  [$ARM rep $REP] server pid $SRV_PID on :$PORT (loading the model ...)"
    wait_ready "$ELOG"
    local MODEL
    MODEL=$(model_id "$PORT") || fail "no model id on :$PORT"
    printf 'Reply with the word OK.' > "$OUT/prompt_warm.txt"
    ask_greedy "$PORT" "$OUT/prompt_warm.txt" 8 "$MODEL" >/dev/null || fail "warm-up failed ($ARM rep $REP)"
    local q
    for q in 1 2; do
        if [ $q = 1 ]; then printf '%s' "$Q1" > "$OUT/prompt_q1.txt"; else printf '%s' "$Q2" > "$OUT/prompt_q2.txt"; fi
        ask_greedy "$PORT" "$OUT/prompt_q${q}.txt" "$MAXNEW" "$MODEL" \
            > "$OUT/ans_${ARM}_${REP}_q${q}.txt" || fail "question $q failed ($ARM rep $REP)"
    done
    stop_server
    "$PYTHON" - "$ELOG" <<'PY'
import re, sys
# DONE generated prompt_tokens prompt_ms decode_ms finish accepted offered [...]
DONE_RE = re.compile(r"^DONE\s+(\d+)\s+(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)")
done = [DONE_RE.match(l) for l in open(sys.argv[1], encoding="utf-8", errors="replace")]
done = [m for m in done if m]
# the warm-up's DONE line first, then the two questions': tok/s = generated / (decode_ms / 1000)
for m in done[1:3]:
    gen, dec = int(m.group(1)), float(m.group(4))
    print(f"{gen / (dec / 1000.0):.2f}" if dec else "n/a")
PY
}

mode_test() {
    mkdir -p "$OUT"
    echo "== test: the repo's own bit-for-bit gate on the card (moe_route_one_kernel vs moe_route_kernel) =="
    [ -d "$BUILD_DIR" ] || fail "BUILD_DIR $BUILD_DIR does not exist (configure it with -DMAYA_BUILD_TESTS=ON -DMAYA_ENABLE_CUDA=ON; build mode does)"
    # the ctest-exits-0 trap: no tests found is a pass, so list first
    ctest --test-dir "$BUILD_DIR" -N 2>/dev/null | grep -q "glm_route_one_test" \
        || fail "BUILD_DIR has no glm_route_one_test registered (configure it with -DMAYA_BUILD_TESTS=ON -DMAYA_ENABLE_CUDA=ON)"
    echo "  ctest --test-dir $BUILD_DIR -R ^glm_route_one_test$ --output-on-failure"
    ctest --test-dir "$BUILD_DIR" -R "^glm_route_one_test$" --output-on-failure \
        || fail "glm_route_one_test failed - the port's bit-identity claim is falsified on this card"
    echo "  EXACTNESS: the one-pass route's plan, table edits, counters and request are moe_route_kernel's bits"
    echo "             for all 20000 routes x 2 affinity settings (the test's own hashes)"
    echo "  SPEED on vs off: the test's timing line above - 'a route X us (moe_route_kernel) -> Y us (one pass)'"
    echo "             (upstream on a V100: 20.0 -> 16.4 us at affinity 0, 17.8 -> 16.0 at 0.02; the route kernel"
    echo "             itself 43.3 -> 23.4 us with ROUTE_PROF, -24%)"
}

mode_ab() {
    [ -n "$BIN" ] && [ -n "$CFG" ] || fail "MODE=ab wants BIN and CFG"
    [ -f "$CFG" ] || fail "no config at $CFG"
    case "$REPEATS" in ""|*[!0-9]*) fail "REPEATS wants a number" ;; esac
    [ "$REPEATS" -ge 1 ] || fail "REPEATS wants at least 1"
    mkdir -p "$OUT"
    warn_blocked "$CFG" || true
    echo "== ab: exactness + speed, the arms alternating (GLM route-in-one-pass port, T4 sm_75 class) =="
    local rep arm toks tok1 tok2
    for rep in $(seq 1 "$REPEATS"); do
        for arm in on off; do
            toks=$(run_arm "$arm" "$rep")
            tok1=$(printf '%s\n' "$toks" | sed -n 1p)
            tok2=$(printf '%s\n' "$toks" | sed -n 2p)
            echo "  [$arm rep $rep] decode tok/s: q1 ${tok1:-?}  q2 ${tok2:-?}"
        done
    done
    # the exactness verdict: every answer identical across every run of both arms
    local h1 h2 f bad=0
    h1=$(sha256sum "$OUT/ans_on_1_q1.txt" | awk '{print $1}')
    h2=$(sha256sum "$OUT/ans_on_1_q2.txt" | awk '{print $1}')
    for f in "$OUT"/ans_*.txt; do
        case "$f" in
            *_q1.txt) [ "$(sha256sum "$f" | awk '{print $1}')" = "$h1" ] || bad=1 ;;
            *_q2.txt) [ "$(sha256sum "$f" | awk '{print $1}')" = "$h2" ] || bad=1 ;;
        esac
    done
    echo
    echo "== verdict (T4 sm_75 class) =="
    if [ "$bad" = 0 ]; then
        echo "PASS exactness: every greedy answer identical across all runs of both arms"
        echo "      (the routes are bit for bit - the same experts, weights, plan, table edits and request - so"
        echo "       the served tokens cannot move; the test mode's 40000-route hashes are the kernel-level gate)"
    else
        echo "FAIL exactness: an answer differs between the arms or across runs - the port's claim is falsified"
    fi
    echo "      speed: per-arm decode tok/s above (off vs on).  Upstream: the route kernel -24% (43.3 -> 23.4 us,"
    echo "      ROUTE_PROF), deterministic decode -1.0 to -1.1% vs main / -0.35% vs #451+#486, served settings"
    echo "      -3.6%.  The one-pass covers the plain decode routes only - a config with PREFETCH_N/AHEAD/"
    echo "      ROUTE_LOG/RESIDENT_* (warned above) or DFlash2's batched windows keeps moe_route_kernel, and"
    echo "      the delta shrinks toward zero with the share of routes it does not cover."
    [ "$bad" = 0 ] || exit 2
}

mode_prof() {
    [ -n "$BIN" ] && [ -n "$CFG" ] || fail "MODE=prof wants BIN and CFG"
    [ -f "$CFG" ] || fail "no config at $CFG"
    [ -n "$PROMPT_TOK" ] || fail "MODE=prof wants PROMPT_TOK (the prompt's token ids, commas or whitespace)"
    mkdir -p "$OUT"
    warn_blocked "$CFG" || true
    echo "== prof: the route kernel's phase cycles per arm (one-shot, SAGUARO_GLM_ROUTE_PROF=1) =="
    local arm cfg args log
    # the config's args, minus what the script supplies or what writes outside OUT
    args=$("$PYTHON" - "$CFG" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
DROP_VALUE = {"--tokens", "--tokens-file", "--max-new", "--seed", "--top-k", "--temperature",
              "--prompt-cache", "--prompt-cache-every", "--prompt-cache-root"}
DROP_FLAG = {"--serve", "--greedy"}
args, i = list(cfg.get("args") or []), 0
while i < len(args):
    a = args[i]
    if a in DROP_VALUE:
        i += 2
        continue
    if a in DROP_FLAG:
        i += 1
        continue
    print(a)
    i += 1
PY
    ) || fail "could not filter the config's args"
    mapfile -t CFG_ARGS < <(printf '%s\n' "$args" | sed '/^$/d')
    # the config's env, exported for the run (the one-shot has no server to apply it)
    local -a ENVS=()
    mapfile -t ENVS < <("$PYTHON" - "$CFG" <<'PY'
import json, sys
for k, v in (json.load(open(sys.argv[1], encoding="utf-8")).get("env") or {}).items():
    print(f"{k}={v}")
PY
    )
    for arm in off on; do
        log=$OUT/prof_${arm}.log
        echo "  [$arm] SAGUARO_GLM_ROUTE_ONE=$([ $arm = on ] && echo 1 || echo 0) SAGUARO_GLM_ROUTE_PROF=1"
        env "${ENVS[@]}" "SAGUARO_GLM_ROUTE_ONE=$([ $arm = on ] && echo 1 || echo 0)" SAGUARO_GLM_ROUTE_PROF=1 \
            "$BIN" ${CFG_ARGS[@]+"${CFG_ARGS[@]}"} --tokens "$PROMPT_TOK" --max-new "$MAXNEW" --greedy \
            >"$log" 2>&1 || fail "the $arm arm's engine run failed - see $log"
        local line
        line=$(grep "glm route prof:" "$log" | head -2)
        if [ -z "$line" ]; then
            echo "  [$arm] WARN: no 'glm route prof:' line in $log (the engine's atexit print) - the arm measured nothing"
        else
            printf '%s\n' "$line" | sed 's/^/  /'
        fi
        grep "^DONE\|glm stat:" "$log" | head -2 | sed 's/^/  /' || true
    done
    echo
    echo "== verdict: the route kernel's cycles per phase above (off vs on; block 0, averaged over the routes) =="
    echo "      upstream on a V100: 43.3 us (main) -> 30.7 (#451+#486) -> 23.4 us (-24%) with this commit;"
    echo "      the one-pass removes the serial plan loop, so the plan phases (4-7) shrink most."
}

mode_build() {
    mkdir -p "$OUT"
    local BD=$OUT/build-${BUILD_KIND}-${BUILD_ARCH}
    echo "== build: saguaro-glm (+ glm_route_one_test on cuda), ${BUILD_KIND} arch ${BUILD_ARCH} (a build only - no GPU is used, no model loaded) =="
    local -a conf=(cmake -G Ninja -S . -B "$BD" -DCMAKE_BUILD_TYPE=Release -DMAYA_BUILD_TESTS=ON)
    local -a bld
    if [ "$BUILD_KIND" = cuda ]; then
        conf+=(-DMAYA_ENABLE_CUDA=ON "-DCMAKE_CUDA_ARCHITECTURES=${BUILD_ARCH}")
        bld=(cmake --build "$BD" --target maya glm_route_one_test -j "$JOBS")
        [ "$BUILD_ARCH" = 61 ] && echo "  note: a CUDA 12.x toolkit builds sm_61; CUDA 13 refuses it"
    elif [ "$BUILD_KIND" = hip ]; then
        conf+=(-DMAYA_ENABLE_HIP=ON "-DCMAKE_HIP_ARCHITECTURES=${BUILD_ARCH}")
        bld=(cmake --build "$BD" --target maya -j "$JOBS")
    else
        fail "BUILD_KIND wants cuda or hip"
    fi
    echo "  ${conf[*]}"
    echo "  ${bld[*]}"
    nice -n 19 "${conf[@]}" || fail "the ${BUILD_KIND} configure failed"
    nice -n 19 "${bld[@]}" || fail "the ${BUILD_KIND} build failed"
    echo "  PASS: built for ${BUILD_KIND} arch ${BUILD_ARCH}"
    if [ "$BUILD_KIND" = hip ]; then
        echo "      (the new kernel compiles under ROCm - the same .cu sources; GLM is not served on this class,"
        echo "       so no exactness/speed applies; the test target is CUDA-only and was not built)"
    else
        echo "      (glm_route_one_test built: run MODE=test BUILD_DIR=$BD on the card for the bit-for-bit gate)"
    fi
}

mode_dry() {
    echo "== dry: the commands each mode would run (nothing is run) =="
    echo "test:    ctest --test-dir $BUILD_DIR -N | grep glm_route_one_test   (the listing pre-check)"
    echo "         ctest --test-dir $BUILD_DIR -R ^glm_route_one_test$ --output-on-failure"
    echo "ab:      for rep in 1..$REPEATS, arm in on,off alternating:"
    echo "         serve.server --config \$OUT/config_<arm>_<rep>.json --port $PORT   (test copy of CFG:"
    echo "         exe=<BIN>, log+slot-dir under \$OUT, api_key dropped, env += SAGUARO_GLM_ROUTE_ONE=<arm>;"
    echo "         the card's own args kept)"
    echo "         warm-up 8 tokens, then the two fixed greedy questions at MAXNEW=$MAXNEW;"
    echo "         answers compared across all runs (exit 2 on any difference), DONE-line tok/s per arm"
    echo "prof:    for arm in off,on:"
    echo "         env <config's env> SAGUARO_GLM_ROUTE_ONE=<arm> SAGUARO_GLM_ROUTE_PROF=1 \\"
    echo "             <BIN> <config's args minus --serve/--tokens/--tokens-file/--max-new/--seed/--top-k/"
    echo "             --temperature/--prompt-cache*/--greedy> --tokens \$PROMPT_TOK --max-new $MAXNEW --greedy"
    echo "         then grep 'glm route prof:' + DONE/glm stat lines from \$OUT/prof_<arm>.log"
    echo "build:   cmake -G Ninja -S . -B \$OUT/build-<kind>-<arch> -DCMAKE_BUILD_TYPE=Release -DMAYA_BUILD_TESTS=ON"
    echo "         -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=$BUILD_ARCH   (cuda: + --target maya glm_route_one_test)"
    echo "         -DMAYA_ENABLE_HIP=ON -DCMAKE_HIP_ARCHITECTURES=$BUILD_ARCH      (hip:  --target maya only)"
    echo "         each under nice -n 19"
}

case "$MODE" in
    test)  mode_test ;;
    ab)    mode_ab ;;
    prof)  mode_prof ;;
    build) mode_build ;;
    dry)   mode_dry ;;
    *)     echo "unknown MODE=$MODE (test|ab|prof|build|dry)"; exit 1 ;;
esac