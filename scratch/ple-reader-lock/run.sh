#!/usr/bin/env bash
# scratch/ple-reader-lock/run.sh - the manager's card-window script for port-ple-reader-lock
# (PLAN-port-ple-reader-lock.md): the PLE reader's basalt cce2964d port - the worker submits its reads outside
# its lock and collect spins up to 2 ms before it sleeps - A/B'd on a card (before/after decode speed + exact
# tokens) with the CPU-only reader gates alongside.  Base: saguaro/dev with the task's commits.
#
# NEVER run this on a worktree box: the ab mode loads a model on a card.  This run tested dry mode only.
#
#   run.sh ab    BIN_BEFORE BIN_AFTER MODEL CONFIG PORT
#   run.sh host  HOST_BUILD=<configured cmake build dir>        (no positional args)
#   run.sh dry   BIN_BEFORE BIN_AFTER MODEL CONFIG PORT
#
#   BIN_BEFORE  the QFN engine binary built at the task's BASE (saguaro/dev, ec20e9978 - the cmake target
#               strata builds saguaro-qfn; e.g. the base build's)
#   BIN_AFTER   the same, built at the task's HEAD (the port's commits)
#   MODEL       the model GGUF (shard 1) - passed to the engine as --native
#   CONFIG      the production config JSON, READ-ONLY.  Its "args" carry the residency/kv settings; this
#               script drops what it replaces (--model --native --serve --batch --slots --tokens
#               --tokens-file --max-new --session-dir --ple-io --window-hashes --expert-profile-save
#               --expert-profile-save-every) and passes the rest through.  Its "env" is NOT applied
#               (production env may point at install paths): pass what a run needs via ENVS.  Its "cwd"
#               (when absolute) and the PACK/INSTALL knobs below place the relative paths.
#   PORT        this instance's port.  The measurements run engine-direct and bind nothing; PORT is the
#               window's instance bookkeeping: the production port (PROD_PORT, default 5812) is refused and
#               an occupied port stops a real run (a stale test instance - clear it or pick another port).
#
# modes:
#   ab      per repetition (REPEATS, default 2), arms alternating (before, after, ...): one engine run on
#           PROMPT_TOK (a pretokenized prompt, commas or whitespace) with --ple-io direct forced - the path
#           the port changes - MAXNEW tokens generated.  Prints the decode/prefill tok/s and TTFT per run,
#           then the verdict: the greedy tokens must be IDENTICAL across every run of both arms (exit 2 if
#           any run differs - the port's exactness claim falsified) and the per-arm decode tok/s figures.
#           The runs are one-shot (no server, nothing bound); each reloads the model, so a card window pays
#           the load per run - REPEATS 1 is the cheap shape, 2 the drift-guarded one.
#   host    the CPU-only reader gates, one at a time, from HOST_BUILD (the configured cmake build dir):
#           ple_reader_selftest, ple_reader_concurrency, ple_reader_stress via ctest.  Run on a QUIET
#           machine: the selftest's injected-delay block is a disk-latency assertion (the bs1p4 review's
#           MEDIUM-1) and goes false-negative red under load - a red there on a loaded box is the flake,
#           not the port (the port's exactness is proven off-card: scratch/ple-reader-lock/identity.cpp's
#           deterministic workload is byte-identical pre/post across 16 configurations).
#   dry     print every command ab+host would run; run nothing, write nothing.
#
# env:
#   PROMPT_TOK  the prompt's token ids (commas or whitespace separated) - required by a real ab run
#   MAXNEW      tokens to generate (default 256)
#   REPEATS     ab's repetitions per arm, arms alternating (default 2)
#   HOST_BUILD  the configured cmake build dir for host mode (ctest --test-dir)
#   PACK        tokenizer pack dir (default: the config's "tokenizer", resolved against INSTALL)
#   INSTALL     the root the config's relative paths resolve against and the engine's cwd (default: the
#               config's "cwd" when absolute, else the caller's directory)
#   OUT         output dir (default: <this script's dir>/out)
#   ENVS        extra KEY=VALUE pairs (space-separated, no spaces inside a value) for every engine run
#   PYTHON      python interpreter (default /opt/llm/saguaro/.venv/bin/python, falling back to python3)
#   PROD_PORT   the production port to refuse (default 5812)
#
# safety: reads CONFIG (and the model/pack it names) and writes only under OUT (the engine runs with
# --session-dir under OUT and without --expert-profile-save, so a one-shot run persists nothing of its own
# outside OUT); never writes, signals or binds anything of the production install; never kills a process
# that is not its own engine child.
set -u -o pipefail

(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4) )) \
  || { echo "needs bash >= 4.4 (empty-array expansion under set -u)" >&2; exit 1; }

usage() {
  cat >&2 <<'USAGE'
usage: run.sh ab    BIN_BEFORE BIN_AFTER MODEL CONFIG PORT
       run.sh host  (HOST_BUILD=<configured cmake build dir>)
       run.sh dry   BIN_BEFORE BIN_AFTER MODEL CONFIG PORT
  ab     before/after A/B on PROMPT_TOK with --ple-io direct: decode tok/s + exact-token verdict (exit 2 on a difference)
  host   the CPU-only reader gates (selftest, concurrency, stress) from HOST_BUILD, one at a time
  dry    print every command the two modes would run; run nothing
  the arguments and every knob (PROMPT_TOK, MAXNEW, REPEATS, HOST_BUILD, PACK, INSTALL, OUT, ENVS,
  PYTHON, PROD_PORT): read the header of this file.
USAGE
}

die()  { echo "FAIL: $*" >&2; exit 1; }
warn() { echo "WARN: $*" >&2; }
say()  { printf '\n== %s ==\n' "$*"; }

MODE=${1:-}
case "$MODE" in ab|host|dry) shift ;; *) usage; exit 1 ;; esac

PROD_PORT=${PROD_PORT:-5812}
PACK=${PACK:-}
INSTALL=${INSTALL:-}
OUT=${OUT:-}
PROMPT_TOK=${PROMPT_TOK:-}
MAXNEW=${MAXNEW:-256}
REPEATS=${REPEATS:-2}
HOST_BUILD=${HOST_BUILD:-}
ENVS=${ENVS:-}
PYTHON=${PYTHON:-/opt/llm/saguaro/.venv/bin/python}
if [ -x "$PYTHON" ]; then :; else PYTHON=python3; fi
command -v "$PYTHON" >/dev/null 2>&1 || die "no python interpreter (tried $PYTHON and python3)"
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ -n "$OUT" ] || OUT=$HERE/out

# every path the ENGINE sees must be absolute: its cwd is INSTALL, not the caller's directory
abs() { "$PYTHON" -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"; }

BIN_BEFORE= BIN_AFTER= MODEL= CONFIG= PORT=
case "$MODE" in
  host)
    : ;;
  *)
    [ $# -eq 5 ] || { usage; exit 1; }
    BIN_BEFORE=${1:-${BIN_BEFORE:-}}
    BIN_AFTER=${2:-${BIN_AFTER:-}}
    MODEL=${3:-${MODEL:-}}
    CONFIG=${4:-${CONFIG:-}}
    PORT=${5:-${PORT:-}}
    [[ -n $BIN_BEFORE && -n $BIN_AFTER && -n $MODEL && -n $CONFIG && -n $PORT ]] || { usage; exit 1; }
    ;;
esac

OUT=$(abs "$OUT")

[[ $MAXNEW =~ ^[0-9]+$ ]] && [ "$MAXNEW" -ge 1 ] || die "MAXNEW must be a positive integer (got '$MAXNEW')"
[[ $REPEATS =~ ^[0-9]+$ ]] && [ "$REPEATS" -ge 1 ] || die "REPEATS must be a positive integer (got '$REPEATS')"

if [ "$MODE" != host ]; then
  BIN_BEFORE=$(abs "$BIN_BEFORE")
  BIN_AFTER=$(abs "$BIN_AFTER")
  MODEL=$(abs "$MODEL")
  CONFIG=$(abs "$CONFIG")
  [ -n "$PROMPT_TOK" ] && PROMPT_TOK=$(abs "$PROMPT_TOK")

  [[ $PORT =~ ^[0-9]+$ ]] && [ "$PORT" -ge 1024 ] && [ "$PORT" -le 65535 ] \
    || die "PORT must be an integer in 1024..65535 (got '$PORT')"
  [ "$PORT" != "$PROD_PORT" ] \
    || die "PORT $PORT is the production port - this script never touches the production install"

  port_in_use() { timeout 2 bash -c "exec 3<>/dev/tcp/127.0.0.1/$PORT" 2>/dev/null; }
  if port_in_use; then
    if [ "$MODE" = dry ]; then
      warn "port $PORT is occupied - a real run would refuse it (a stale test instance? clear it or pick another port)"
    else
      die "port $PORT is occupied - a stale test instance? clear it or pick another port"
    fi
  fi
fi

# ---- the config: read-only; its args filtered, its paths resolved ---------------------------------------------
if [ "$MODE" != host ]; then
  [ -f "$CONFIG" ] || die "no config at $CONFIG"
  CFG_META=$("$PYTHON" - "$CONFIG" <<'PY'
import json, os, sys
cfg = json.load(open(sys.argv[1]))
cwd = cfg.get("cwd") or ""
# the install root the config's relative paths hang off: an explicit INSTALL env wins, else the config's
# absolute "cwd", else the caller's directory (".")
install = os.environ.get("INSTALL") or (cwd if os.path.isabs(cwd) else "") or "."
print(install)
print(cfg.get("tokenizer") or "")
PY
  ) || die "could not parse the config $CONFIG"
  mapfile -t CFG_META_LINES <<< "$CFG_META"
  CFG_INSTALL=${CFG_META_LINES[0]}
  CFG_TOK=${CFG_META_LINES[1]}

  # INSTALL is the engine's cwd and the base for the config's relative paths; make it concrete (absolute) so a
  # relative PACK or a session path under OUT cannot drift between the caller's directory and the engine's.
  [ -n "$INSTALL" ] || INSTALL=$CFG_INSTALL
  case "$INSTALL" in /*) : ;; *) INSTALL=$(abs "$INSTALL") ;; esac

  # PACK: the env wins (resolved against the caller's directory, the way a person means it); otherwise the
  # config's "tokenizer", which hangs off the install root.  Either way the engine sees an absolute --pack.
  if [ -n "$PACK" ]; then
    case "$PACK" in /*) : ;; *) PACK=$(abs "$PACK") ;; esac
  elif [ -n "$CFG_TOK" ]; then
    case "$CFG_TOK" in /*) PACK=$CFG_TOK ;; *) PACK=$(abs "$INSTALL/$CFG_TOK") ;; esac
  fi

  # what the script replaces or drops; everything else in the config's args passes through unchanged
  # (one arg per line - an engine arg is a path or a number, never a newline).  --ple-io is dropped and
  # forced to direct: the port changes the direct reader's worker, and the config's own setting (ram/mmap
  # never reach PleReader) would hide the change.
  CFG_ARGS_OUT=$("$PYTHON" - "$CONFIG" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
args = list(cfg.get("args") or [])
DROP_VALUE = {"--model", "--native", "--tokens", "--tokens-file", "--max-new",
              "--session-dir", "--ple-io", "--window-hashes",
              "--expert-profile-save", "--expert-profile-save-every", "--batch", "--slots"}
DROP_FLAG = {"--serve"}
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
for a in kept:
    print(a)
PY
  ) || die "could not filter the config's args"
  CFG_ARGS=()
  if [ -n "$CFG_ARGS_OUT" ]; then
    while IFS= read -r a || [ -n "$a" ]; do CFG_ARGS+=("$a"); done < <(printf '%s\n' "$CFG_ARGS_OUT")
  fi

  if [ -n "$PACK" ] && [ ! -d "$PACK" ]; then
    if [ "$MODE" = dry ]; then warn "the pack dir $PACK does not exist here"
    else die "the pack dir $PACK does not exist (set PACK, or the config's \"tokenizer\" is wrong)"; fi
  fi
  if [ "$MODE" != dry ]; then
    [ -x "$BIN_BEFORE" ] || die "no engine at $BIN_BEFORE"
    [ -x "$BIN_AFTER" ]  || die "no engine at $BIN_AFTER"
    [ -f "$MODEL" ]      || die "no model at $MODEL"
    [ -d "$INSTALL" ]    || die "INSTALL $INSTALL does not exist (the engine's cwd and the config's relative paths)"
    [ -f "$PROMPT_TOK" ] || die "PROMPT_TOK $PROMPT_TOK does not exist (a pretokenized prompt: commas or whitespace)"
  else
    [ -x "$BIN_BEFORE" ] || warn "no engine at $BIN_BEFORE"
    [ -x "$BIN_AFTER" ]  || warn "no engine at $BIN_AFTER"
    [ -f "$MODEL" ]      || warn "no model at $MODEL"
    [ -d "$INSTALL" ]    || warn "INSTALL $INSTALL does not exist here"
    [ -f "$PROMPT_TOK" ] || warn "PROMPT_TOK $PROMPT_TOK does not exist here"
  fi
fi

CHILD=""
on_term() { [ -n "$CHILD" ] && kill "$CHILD" 2>/dev/null; exit 130; }
trap on_term INT TERM

# the engine command prefix: the manager's ENVS, then the binary, the pack, the config's args (all before the
# binary's own - env(1) reads NAME=VALUE only up to the command); the callers add the run's own args
cmd_prefix() {
  RUN_CMD=(env)
  local kv
  for kv in $ENVS; do RUN_CMD+=("$kv"); done
  RUN_CMD+=("$1")
  [ -n "$PACK" ] && RUN_CMD+=(--pack "$PACK")
  [ ${#CFG_ARGS[@]} -gt 0 ] && RUN_CMD+=("${CFG_ARGS[@]}")
}

print_cmd() { printf '%q ' "${RUN_CMD[@]}"; printf '\n'; }

# run_cmd <description> <logfile> <errfile> - runs RUN_CMD (built by the callers) with the engine's cwd at INSTALL
run_cmd() {
  local desc=$1 out=$2 err=$3 rc t0
  say "$desc"
  t0=$SECONDS
  ( cd "$INSTALL" && exec "${RUN_CMD[@]}" ) >"$out" 2>"$err" &
  CHILD=$!
  wait "$CHILD"; rc=$?
  CHILD=""
  if [ "$rc" != 0 ]; then
    warn "$desc: the engine exited $rc - last of $err:"
    tail -20 "$err" >&2
    die "$desc: engine run failed (log: $out)"
  fi
  echo "   done in $((SECONDS - t0)) s (engine log: $out)"
}

# the engine's own figures: "output  : <ids>", "decode ... -> X tok/s", "prefill ... -> X tok/s (time to first token Y ms)"
out_line()   { sed -nE 's/^output  :[[:space:]]*//p' "$1" | head -1; }
decode_fig() { awk '$1 == "decode"  {print $2, $5, $8; exit}' "$1"; }
prefill_fig() { awk '$1 == "prefill" {print $2, $5, $8, $(NF-1); exit}' "$1"; }

plan_ab() {
  local rep arm bin
  for rep in $(seq 1 "$REPEATS"); do
    for arm in before after; do
      if [ "$arm" = before ]; then bin=$BIN_BEFORE; else bin=$BIN_AFTER; fi
      cmd_prefix "$bin"
      RUN_CMD+=(--native "$MODEL" --tokens-file "$PROMPT_TOK" --max-new "$MAXNEW"
                --ple-io direct --session-dir "$OUT/sessions")
      if [ "$MODE" = dry ]; then
        printf '# ab: rep %s arm %s\n' "$rep" "$arm"
        print_cmd
      else
        run_cmd "ab: rep $rep arm $arm ($bin)" "$OUT/ab-$arm-$rep.out" "$OUT/ab-$arm-$rep.err"
      fi
    done
  done
  [ "$MODE" = dry ] || report_ab
}

report_ab() {
  local rep arm out dec pre
  printf '\n%-8s %-5s %-12s %-12s %-12s %-12s\n' "arm" "rep" "decode_ms" "decode_tps" "prefill_tps" "ttft_ms"
  for rep in $(seq 1 "$REPEATS"); do
    for arm in before after; do
      out="$OUT/ab-$arm-$rep.out"
      dec=$(decode_fig "$out"); pre=$(prefill_fig "$out")
      [ -n "$dec" ] || { tail -20 "$out" >&2; die "arm $arm rep $rep: no decode figure (did the run generate?)"; }
      printf '%-8s %-5s %-12s %-12s %-12s %-12s\n' "$arm" "$rep" \
             "$(echo "$dec" | awk '{print $2}')" "$(echo "$dec" | awk '{print $3}')" \
             "$(echo "$pre" | awk '{print $3}')" "$(echo "$pre" | awk '{print $4}')"
    done
  done
  # exactness: every run's greedy tokens identical, before and after alike, and never empty
  local first="" cur bad=0
  for rep in $(seq 1 "$REPEATS"); do
    for arm in before after; do
      out="$OUT/ab-$arm-$rep.out"
      cur=$(out_line "$out")
      if [ -z "$cur" ]; then
        warn "arm $arm rep $rep: the engine printed no output line (log: $out)"
        bad=1
      elif [ -z "$first" ]; then
        first=$cur
      elif [ "$cur" != "$first" ]; then
        warn "arm $arm rep $rep: the tokens differ from the first run's"
        bad=1
      fi
    done
  done
  if [ "$bad" != 0 ]; then
    echo "EXACTNESS: FAILED - the runs' tokens differ (the port's exactness claim falsified)"
    exit 2
  fi
  echo "EXACTNESS: OK - all $((REPEATS * 2)) runs produced identical tokens (before and after alike)"
  # speed: the per-arm decode tok/s figures
  {
    for arm in before after; do
      local tps min max n
      tps=$(for rep in $(seq 1 "$REPEATS"); do decode_fig "$OUT/ab-$arm-$rep.out" | awk '{print $3}'; done)
      n=$(printf '%s\n' "$tps" | wc -l)
      min=$(printf '%s\n' "$tps" | sort -g | head -1)
      max=$(printf '%s\n' "$tps" | sort -g | tail -1)
      printf '%-8s decode tok/s over %s run(s): %s (min %s, max %s)\n' "$arm" "$n" \
             "$(printf '%s\n' "$tps" | awk '{s+=$1} END {printf "%.2f", s/NR}')" "$min" "$max"
    done
  } | tee "$OUT/ab-summary.txt"
  echo "(summary: $OUT/ab-summary.txt; the runs' logs: $OUT/ab-<arm>-<rep>.out)"
}

plan_host() {
  local t rc
  if [ -z "$HOST_BUILD" ]; then
    if [ "$MODE" = dry ]; then warn "HOST_BUILD is not set - no host gates to print (a real run needs it)"
    else die "HOST_BUILD is not set (the configured cmake build dir)"; fi
    return 0
  fi
  HOST_BUILD=$(abs "$HOST_BUILD")
  if [ ! -d "$HOST_BUILD" ] && [ "$MODE" != dry ]; then die "HOST_BUILD $HOST_BUILD does not exist"; fi
  for t in ple_reader_selftest ple_reader_concurrency ple_reader_stress; do
    if [ "$MODE" = dry ]; then
      printf '# host: %s\n' "$t"
      printf '%q ' ctest --test-dir "$HOST_BUILD" -R "^$t\$" --output-on-failure; printf '\n'
    else
      say "ctest $t"
      ctest --test-dir "$HOST_BUILD" -R "^$t\$" --output-on-failure
      rc=$?
      if [ "$rc" != 0 ]; then
        warn "ctest $t exited $rc"
        [ "$t" = ple_reader_selftest ] && \
          warn "if the only failure is ple_reader_test.cpp's injected-delay block (\"no read was held back\"), the disk is slower than the 3 ms injection on a loaded box - the bs1p4 review's MEDIUM-1 flake, false negative on base as well as on the port; re-run quiet"
      fi
    fi
  done
}

# ---- go ----------------------------------------------------------------------------------------------------------
if [ "$MODE" != dry ] && [ "$MODE" != host ]; then
  mkdir -p "$OUT" "$OUT/sessions" || die "cannot create $OUT"
  : > "$OUT/ab-summary.txt"
fi

case "$MODE" in
  ab) plan_ab ;;
  host) plan_host ;;
  dry)
    printf '# dry run: nothing is executed, nothing is written.\n'
    printf '# BIN_BEFORE=%s BIN_AFTER=%s MODEL=%s CONFIG=%s PORT=%s INSTALL=%s PACK=%s OUT=%s\n' \
           "$BIN_BEFORE" "$BIN_AFTER" "$MODEL" "$CONFIG" "$PORT" "$INSTALL" "${PACK:-<engine default>}" "$OUT"
    printf '# PROMPT_TOK=%s MAXNEW=%s REPEATS=%s HOST_BUILD=%s\n' "${PROMPT_TOK:-<unset>}" "$MAXNEW" "$REPEATS" "${HOST_BUILD:-<unset>}"
    plan_ab
    plan_host
    ;;
esac