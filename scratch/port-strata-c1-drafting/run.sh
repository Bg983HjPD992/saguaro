#!/usr/bin/env bash
# scratch/port-strata-c1-drafting/run.sh - the manager's card script for the C1 structured-output drafting port
# (Strata de8d8c508, REPORT-up-strata-1207 top-10 item 8: the SuffixDrafter's consensus lookup and numeric
# progression drafter - SAGUARO_SUFFIX_CONS / SAGUARO_SUFFIX_DIGIT0, default off; engines/qfn's host-side draft
# sources beside the MTP chain, the report's named gap).
#
# ONE build serves both arms: the switch is an env (the OFF arm is the engine's environment without the two
# variables - the plain suffix drafter by construction: cons_single_ = 0 / digit0_ = -1 make propose() the old
# body verbatim), and the answers are decided by the verify window, so the greedy tokens cannot move between
# the arms; the measurement is decode tok/s on structured output (bench/c1json's prompts, the ported driver).
#
# HOST CLASSES this port touches (PLAN-port-strata-c1-drafting.md, the 12-07 rule).  The change is host-side C++
# (engines/qfn's strata_spec: suffix_drafter.cpp/hpp) plus two lines in generate.cpp - code every backend
# compiles (the Metal project lists the spec sources and generate.cpp itself, engines/qfn/metal/CMakeLists.txt
# :105/:131), so all four classes build it:
#   T4 sm_75 (4x)      - APPLIES, the served class (Qwen3.8-Flash-Next / Qwen4-35B-A3B on 4x T4).  Modes: host
#                        (the CPU gate), build (BUILD_KIND=cuda BUILD_ARCH=75), ab (the exactness + speed grade).
#   RX 9070 XT gfx1201 - APPLIES to the build (the host code + generate.cpp compile under ROCm's clang; the port
#                        adds no CUDA/HIP-specific code - plain C++17) and to ab where the card serves Qwen4
#                        (the window-width bit caveat in docs/SETTINGS.md's --suffix-draft row is the ds4
#                        engine's, not QFN's verify contract - the ab run is the per-class proof either way).
#                        Modes: build (BUILD_KIND=hip BUILD_ARCH=gfx1201), ab.
#   P40 sm_61          - APPLIES to a single-P40 QFN build (the same host code; a CUDA 12.x toolkit - CUDA 13
#                        refuses sm_61, tools/build.py says so up front).  Modes: build (BUILD_KIND=cuda
#                        BUILD_ARCH=61), ab (optional - no row owed where the class only compiles).
#   Mac Metal          - APPLIES to the build (the Metal engine compiles the shared spec sources and
#                        generate.cpp).  Modes: build (BUILD_KIND=metal), ab where a Mac serves Qwen4.
#
# Per class the script prints (ab mode): EXACTNESS - the greedy ids of every C1 prompt identical between the two
# arms (exit 2 falsifies the bit-identity claim and names the first differing prompt and its common prefix; a
# moved answer is a NEG grade - tools/qfn/kl.py is the follow-up measurement) and SPEED on vs off - the median
# decode tok/s per arm, overall and per kind, from the engine's own DONE decode_ms (the driver records them).
# Grading: POS = the C1 kinds (count/csv/toolcall/extract/table/array) move and free does not; NEU = nothing
# moves; NEG = an answer moved or the C1 kinds regress.  host mode prints the repo's own CPU gate
# (suffix_drafter_test - the ported unit tests); build mode is the per-class compile gate.  Nothing here runs
# the engine off a card.
#
# Usage (env vars, the house card-script way):
#   MODE=host|build|ab|dry \
#   [BIN=<the engine binary, default the config's "exe">] [CFG=<the card's Qwen4 config JSON>] \
#   [OUT=scratch/port-strata-c1-drafting/out] [REPEATS=1] [KINDS=] [SIZES=] [ENVS="K=V ..."] \
#   [CONS=12] [DIGIT0=15] [TOK=] [TEMPLATE=] [PY=auto] \
#   [BUILD_DIR=OUT/build-<kind>-<arch>] [BUILD_KIND=cuda] [BUILD_ARCH=75] [JOBS=16] \
#   ./scratch/port-strata-c1-drafting/run.sh
#
# host: the CPU gate, a FRESH configure of engines/qfn (no GPU backend, -DSAGUARO_BUILD_TESTS=ON) into
#       OUT/host-build + --target suffix_drafter_test + the ctest pair with the listing pre-check first (ctest
#       exits 0 when it finds no tests and an unbuilt suite would pass silently).  Runs anywhere.
# build: tools/build.py into a NEW dir under nice -n 19 (cuda: BUILD_ARCH=75 the T4 pair, 61 the P40 with a
#       CUDA 12.x toolkit; hip: BUILD_ARCH=gfx1201; metal: the Mac).  A compile gate - no model, no GPU use.
# ab:   the two-arm measurement with bench/c1json/c1json_run.py (the ported driver): the OFF arm first (its
#       result file is the --ref), then the ON arm (SAGUARO_SUFFIX_CONS=$CONS, SAGUARO_SUFFIX_DIGIT0=$DIGIT0
#       through --env) against it, greedy, one request at a time, over the C1 prompts (KINDS/SIZES filter the
#       seven kinds x two sizes; the default is all).  The engine's argv comes from CFG's "args" with the
#       server and one-shot flags dropped (the list below) and --serve added; CFG's "env" is NOT applied (pass
#       what a run needs via ENVS - both arms get the same).  Needs: the card, CFG, the pack's tokenizer.json
#       and a chat template (TOK/TEMPLATE below), and a python with the tokenizers + jinja2 packages (PY; the
#       install's .venv when it has them).  The production config is read-only; everything written lands under
#       OUT.  No port is opened (the driver runs the engine as its own child over stdin/stdout).
# dry:  prints every command the modes would run and runs nothing.
#
# The config-args filter drops: --serve (re-added), --batch --slots --parallel --batch-mtp --batch-groups
# (the driver is one request at a time), --ids --tokens --tokens-file --window-hashes (the driver sends its own
# prompts; a diagnostic), --session-dir and its --session-dir-* family (no session writes from a measurement).
# Everything else - the pack, the PLE, --mtp, --spec, --kv, --gpu, the tuning - is kept.
#
# TOK/TEMPLATE defaults: TOK is $CFG's "tokenizer" (the folder with the tokenizer.json the server encodes
# prompts with, docs/SETTINGS.md's config keys) + /tokenizer.json, or the file itself when "tokenizer" names
# one; TEMPLATE is $TOK's folder's chat_template.jinja when it is there, else tools/qwen4/chat_template.jinja
# (the tree's Qwen4 template).  SAGUARO_SUFFIX_DIGIT0's default 15 is the Qwen4 tokenizer's '0' id - check it
# against the pack's tokenizer (the C1 README says the same).

set -eu
(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4) )) \
  || { echo "needs bash >= 4.4 (empty-array expansion under set -u)" >&2; exit 1; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"

MODE=${MODE:-dry}
OUT=${OUT:-scratch/port-strata-c1-drafting/out}
REPEATS=${REPEATS:-1}
KINDS=${KINDS:-}
SIZES=${SIZES:-}
ENVS=${ENVS:-}
CONS=${CONS:-12}
DIGIT0=${DIGIT0:-15}
TOK=${TOK:-}
TEMPLATE=${TEMPLATE:-}
BIN=${BIN:-}
CFG=${CFG:-}
BUILD_KIND=${BUILD_KIND:-cuda}
BUILD_ARCH=${BUILD_ARCH:-}
JOBS=${JOBS:-16}
PY=${PY:-$([ -x /opt/llm/saguaro/.venv/bin/python ] && echo /opt/llm/saguaro/.venv/bin/python || echo python3)}

die() { echo "run.sh: $*" >&2; exit 1; }

# ---- the config's engine argv (the driver's <engine> ...): "args" minus the server/one-shot flags, --serve on.
# Prints one argument per line (the caller reads them into an array, so a path with a space survives).
engine_args() {   # engine_args CFG
    local cfg=$1
    [ -n "$BIN" ] || BIN=$("$PY" - "$cfg" <<'EOF'
import json, sys
cfg = json.load(open(sys.argv[1]))
print(cfg.get("exe") or "", end="")
EOF
)
    [ -n "$BIN" ] || die "no engine binary: set BIN (the config has no \"exe\" either)"
    [ -e "$BIN" ] || die "engine binary not found: $BIN"
    "$PY" - "$cfg" "$BIN" <<'EOF'
import json, sys, shlex
cfg = json.load(open(sys.argv[1]))
args = cfg.get("args") or []
if isinstance(args, str):
    args = shlex.split(args)
DROP_VALUE = {"--batch", "--slots", "--parallel", "--batch-groups", "--ids", "--tokens",
              "--tokens-file", "--window-hashes"}
DROP_BOOL = {"--serve", "--batch-mtp"}
out, i = [sys.argv[2]], 0
while i < len(args):
    a = args[i]
    if a in DROP_BOOL:
        i += 1
    elif a == "--session-dir" or a.startswith("--session-dir-") or a in DROP_VALUE:
        i += 2
    else:
        out.append(a)
        i += 1
out.append("--serve")
for x in out:
    print(x)
EOF
}

# ---- TOK / TEMPLATE resolution (ab mode)
resolve_tok() {
    if [ -n "$TOK" ]; then
        [ -f "$TOK" ] || die "TOK is not a file: $TOK"
        return
    fi
    [ -n "$CFG" ] || die "ab mode needs CFG (the card's Qwen4 config JSON) or TOK"
    local t
    t=$("$PY" - "$CFG" <<'EOF'
import json, sys
cfg = json.load(open(sys.argv[1]))
print(cfg.get("tokenizer") or "", end="")
EOF
)
    [ -n "$t" ] || die "the config names no \"tokenizer\" folder: set TOK (the pack's tokenizer.json)"
    if [ -d "$t" ]; then
        [ -f "$t/tokenizer.json" ] || die "no tokenizer.json in $t: set TOK"
        TOK=$t/tokenizer.json
    elif [ -f "$t" ]; then
        TOK=$t
    else
        die "the config's \"tokenizer\" is neither a folder nor a file: $t"
    fi
}

resolve_template() {
    if [ -n "$TEMPLATE" ]; then
        [ -f "$TEMPLATE" ] || die "TEMPLATE is not a file: $TEMPLATE"
        return
    fi
    local d
    d=$(dirname "$TOK")
    if [ -f "$d/chat_template.jinja" ]; then
        TEMPLATE=$d/chat_template.jinja
    elif [ -f tools/qwen4/chat_template.jinja ]; then
        TEMPLATE=tools/qwen4/chat_template.jinja
    else
        die "no chat template found (looked in $d and tools/qwen4/): set TEMPLATE"
    fi
}

# the driver's --env flags: ENVS (both arms) + the arm's switches, one per line
driver_env_flags() {   # driver_env_flags <on|off>
    local arm=$1 kv
    if [ "$arm" = on ]; then
        for kv in $ENVS; do echo "--env"; echo "$kv"; done
        echo "--env"; echo "SAGUARO_SUFFIX_CONS=$CONS"
        echo "--env"; echo "SAGUARO_SUFFIX_DIGIT0=$DIGIT0"
    else
        for kv in $ENVS; do echo "--env"; echo "$kv"; done
    fi
}

pick_py() {   # a python with the tokenizers + jinja2 packages (the install's .venv when it has them)
    if ! "$PY" -c "import tokenizers, jinja2" >/dev/null 2>&1; then
        for cand in .venv/bin/python /opt/llm/saguaro/.venv/bin/python; do
            if [ -x "$cand" ] && "$cand" -c "import tokenizers, jinja2" >/dev/null 2>&1; then
                PY=$cand
                return
            fi
        done
    fi
}

build_dir() { echo "$OUT/build-$BUILD_KIND-${BUILD_ARCH:-default}"; }

build_one() {   # build_one <kind> <arch-or-empty>
    local kind=$1 arch=$2
    case "$kind" in
        cuda)  if [ -n "$arch" ]; then nice -n 19 "$PY" tools/build.py "$(build_dir)" --arch "$arch"; else nice -n 19 "$PY" tools/build.py "$(build_dir)"; fi ;;
        hip)   nice -n 19 "$PY" tools/build.py "$(build_dir)" --backend hip --arch "${arch:-gfx1201}" ;;
        metal) nice -n 19 "$PY" tools/build.py "$(build_dir)" --backend metal ;;
        *) die "BUILD_KIND is cuda|hip|metal, not $kind" ;;
    esac
}

verdict() {   # the EXACTNESS + SPEED lines the 12-07 rule asks for, from the two result files
    "$PY" - "$OUT/c1_off.json" "$OUT/c1_on.json" <<'EOF'
import json, statistics, sys
off = json.load(open(sys.argv[1]))
on = json.load(open(sys.argv[2]))
on_runs = on["runs"]
err = [r for r in on_runs if "error" in r]
if err:
    print("EXACTNESS: FAIL - the ON arm errored: %s" % err[0]["error"])
    sys.exit(2)
bad = [r for r in on_runs if r.get("identical") is not True]
if bad:
    r = bad[0]
    print("EXACTNESS: FAIL - %s: the ON arm's answer is not the OFF arm's (common prefix %d of %d); "
          "a moved answer is a NEG grade - measure the spread with tools/qfn/kl.py" %
          (r["id"], r.get("common_prefix", -1), r.get("ref_len", -1)))
    sys.exit(2)
print("EXACTNESS: bit-identical - all %d ON-arm runs equal the OFF arm's greedy ids (the verify window "
      "decides every emitted token; the draft sources only propose)" % len(on_runs))
def med(rs):
    v = [r["decode_tps"] for r in rs if r.get("decode_tps", 0) > 0]
    return statistics.median(v) if v else 0.0
off_runs = [r for r in off["runs"] if "error" not in r]
kinds = sorted({r["kind"] for r in on_runs})
print("SPEED on vs off (median decode tok/s, the engine's own DONE decode_ms):")
o_all, n_all = med(off_runs), med(on_runs)
print("  overall      off %7.2f   on %7.2f   %+6.1f%%" %
      (o_all, n_all, 100.0 * (n_all / o_all - 1.0) if o_all else 0.0))
for k in kinds:
    o = med([r for r in off_runs if r["kind"] == k])
    n = med([r for r in on_runs if r["kind"] == k])
    print("  %-12s off %7.2f   on %7.2f   %+6.1f%%" % (k, o, n, 100.0 * (n / o - 1.0) if o else 0.0))
print("grading: POS = the C1 kinds (count/csv/toolcall/extract/table/array) move and free does not; "
      "NEU = nothing moves; NEG = an answer moved (above) or the C1 kinds regress")
EOF
}

case "$MODE" in
host)
    mkdir -p "$OUT"
    echo "== host: the CPU gate (a fresh configure of engines/qfn, no GPU backend) =="
    nice -n 19 cmake -S engines/qfn -B "$OUT/host-build" -DSAGUARO_BUILD_TESTS=ON
    nice -n 19 cmake --build "$OUT/host-build" --target suffix_drafter_test -j "$JOBS"
    echo "-- the listing pre-check (ctest exits 0 when it finds no tests) --"
    n=$(ctest --test-dir "$OUT/host-build" -N 2>/dev/null | grep -c "Test *#" || true)
    [ "$n" -gt 0 ] || die "the host build registered no tests - the suite did not build"
    echo "-- ctest -R ^suffix_drafter_test\$ --"
    ctest --test-dir "$OUT/host-build" -R '^suffix_drafter_test$' --output-on-failure
    echo "HOST GATE PASSED (the ported unit tests: the numeric progression + consensus cases, configure_from_env)"
    ;;
build)
    mkdir -p "$OUT"
    echo "== build: $BUILD_KIND ${BUILD_ARCH:-default} into $(build_dir) (nice -n 19) =="
    build_one "$BUILD_KIND" "$BUILD_ARCH"
    echo "BUILD OK: $(build_dir)/qfn/saguaro-qfn - the ported host code + generate.cpp compile on this class"
    ;;
ab)
    [ -n "$CFG" ] || die "ab mode needs CFG (the card's Qwen4 config JSON)"
    [ -f "$CFG" ] || die "CFG not found: $CFG"
    [ -d bench/c1json/prompts ] || die "bench/c1json/prompts is missing"
    pick_py
    "$PY" -c "import tokenizers, jinja2" 2>/dev/null || \
        die "the python ($PY) has no tokenizers/jinja2 - pip install them or set PY to one that has"
    resolve_tok
    resolve_template
    mkdir -p "$OUT"
    mapfile -t ECMD < <(engine_args "$CFG")
    mapfile -t EENV < <(driver_env_flags off)
    echo "== ab: the OFF arm (the plain suffix drafter; its result file is the --ref) =="
    # shellcheck disable=SC2086
    "$PY" bench/c1json/c1json_run.py --prompts bench/c1json/prompts --tokenizer "$TOK" --template "$TEMPLATE" \
        --label c1_off --out "$OUT/c1_off.json" --reps "$REPEATS" ${KINDS:+--kinds "$KINDS"} ${SIZES:+--sizes "$SIZES"} \
        "${EENV[@]}" -- "${ECMD[@]}"
    mapfile -t EENV < <(driver_env_flags on)
    echo "== ab: the ON arm (SAGUARO_SUFFIX_CONS=$CONS SAGUARO_SUFFIX_DIGIT0=$DIGIT0) against it =="
    # shellcheck disable=SC2086
    "$PY" bench/c1json/c1json_run.py --prompts bench/c1json/prompts --tokenizer "$TOK" --template "$TEMPLATE" \
        --label c1_on --out "$OUT/c1_on.json" --ref "$OUT/c1_off.json" --reps "$REPEATS" ${KINDS:+--kinds "$KINDS"} ${SIZES:+--sizes "$SIZES"} \
        "${EENV[@]}" -- "${ECMD[@]}"
    echo "== the side-by-side table =="
    "$PY" bench/c1json/summarize.py "$OUT/c1_off.json" "$OUT/c1_on.json"
    verdict
    echo "AB DONE - grade the lines above into plans/q1/PORT-RESULTS.md (the engine logs: $OUT/c1_*.engine.log)"
    ;;
dry)
    echo "== dry: the commands each mode would run (nothing executed) =="
    echo "-- host --"
    echo "cmake -S engines/qfn -B $OUT/host-build -DSAGUARO_BUILD_TESTS=ON"
    echo "cmake --build $OUT/host-build --target suffix_drafter_test -j $JOBS"
    echo "ctest --test-dir $OUT/host-build -N   (the listing pre-check)"
    echo "ctest --test-dir $OUT/host-build -R '^suffix_drafter_test\$' --output-on-failure"
    echo "-- build --"
    echo "nice -n 19 $PY tools/build.py $OUT/build-cuda-75            (cuda, the T4)"
    echo "nice -n 19 $PY tools/build.py $OUT/build-cuda-61 --arch 61  (cuda, the P40; a CUDA 12.x toolkit)"
    echo "nice -n 19 $PY tools/build.py $OUT/build-hip-gfx1201 --backend hip --arch gfx1201"
    echo "nice -n 19 $PY tools/build.py $OUT/build-metal-default --backend metal"
    if [ -n "$CFG" ] && [ -f "$CFG" ]; then
        echo "-- ab (CFG=$CFG; TOK/TEMPLATE resolved from the config, the engine argv its \"args\" minus the"
        echo "   server/one-shot flags plus --serve) --"
        if ! (
            die() { echo "run.sh: $*" >&2; exit 1; }
            resolve_tok
            resolve_template
            mapfile -t ECMD < <(engine_args "$CFG")
            printf '   engine: %s\n' "${ECMD[*]:-<none>}"
            echo "   $PY bench/c1json/c1json_run.py --prompts bench/c1json/prompts --tokenizer $TOK --template $TEMPLATE --label c1_off --out $OUT/c1_off.json --reps $REPEATS ${KINDS:+--kinds $KINDS} ${SIZES:+--sizes $SIZES} -- <engine>"
            echo "   $PY bench/c1json/c1json_run.py --prompts bench/c1json/prompts --tokenizer $TOK --template $TEMPLATE --label c1_on --out $OUT/c1_on.json --ref $OUT/c1_off.json --reps $REPEATS --env SAGUARO_SUFFIX_CONS=$CONS --env SAGUARO_SUFFIX_DIGIT0=$DIGIT0 -- <engine>"
            echo "   $PY bench/c1json/summarize.py $OUT/c1_off.json $OUT/c1_on.json"
            echo "   $PY - $OUT/c1_off.json $OUT/c1_on.json   (the verdict: EXACTNESS + SPEED on vs off)"
        ); then
            echo "   (the config's \"exe\"/tokenizer are not resolvable here - set BIN/TOK/TEMPLATE and re-run dry)"
        fi
    else
        echo "-- ab: needs CFG (the card's Qwen4 config JSON) --"
    fi
    ;;
*)
    die "MODE is host|build|ab|dry, not $MODE"
    ;;
esac