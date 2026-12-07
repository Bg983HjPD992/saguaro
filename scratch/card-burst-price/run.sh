#!/usr/bin/env bash
# scratch/card-burst-price/run.sh - the manager's card-window script for card-burst-price (PLAN-card-burst-price.md):
# price the verify rounds (T = 1..8) of the live QFN binary against burst-replay's edit-heavy turns, and A/B the
# burst-a switch (SAGUARO_BURST_EDIT=0/1) on the same turns.  Base: saguaro/dev with saguaro/q1-burst-a merged.
#
# NEVER run this on a worktree box: it loads a model on a card.  This run tested the dry mode only.
#
#   run.sh <price|burst|dry> BIN MODEL CONFIG PORT
#
#   BIN     the QFN engine binary (the cmake target strata builds saguaro-qfn; e.g. the burst-a build's)
#   MODEL   the model GGUF (shard 1) - passed to the engine as --native
#   CONFIG  the production config JSON, READ-ONLY.  Its "args" carry the residency/kv settings the spec loop
#           needs; this script drops what it replaces (--model --native --serve --batch --slots --tokens
#           --tokens-file --max-new --spec --spec-oracle --spec-follow --spec-corrupt --session-dir
#           --window-hashes --expert-profile-save --expert-profile-save-every) and passes the rest through.
#           Its "env" is NOT applied (production env may point at install paths): pass what a run needs via
#           ENVS.  Its "cwd" (when absolute) and the PACK/INSTALL knobs below place the relative paths.
#   PORT    this instance's port.  The measurements run engine-direct and bind nothing; PORT is the window's
#           instance bookkeeping: the production port (PROD_PORT, default 5812) is refused and an occupied
#           port stops a real run (a stale test instance - clear it or pick another port).
#
# modes:
#   price   per turn, per spec arm (SPECS, default "3 8"): the turn's history with --spec-oracle and
#           --spec-follow over its target ids (every row accepted, every setting processes the same text),
#           SAGUARO_SPEC_T_CYCLE=1..min(spec,8) and SAGUARO_SPEC_TRACE per run.  Prints the engine's own
#           "window cost (ms/round)" line (its mean excludes each width's first round - the graph capture)
#           plus a per-T table (rounds, mean, min, max ms) from the trace, and writes OUT/price-summary.tsv.
#           Widths above the arm's --spec are dropped by the engine (SAGUARO_SPEC_T_CYCLE keeps v <= o.spec),
#           so the --spec 3 arm prices T = 1..3 and the --spec 8 arm T = 1..8.
#   burst   per turn: the same history generated for real (no oracle) twice, SAGUARO_BURST_EDIT=0 and =1,
#           --spec SPEC_BURST (default 8 - the policy cap where the streak trigger lives), --max-new MAXNEW
#           (default: the turn's target token count).  Prints decode tok/s per arm and whether the greedy
#           tokens are identical; exit 2 if any turn's tokens differ (the burst-a identity claim falsified).
#   dry     print every command price+burst would run; run nothing, write nothing.
#
# env:
#   TURNS_DIR  burst-replay's turns dir (saguaro/q1-burst-replay's turn set: <id>.hist.ids / <id>.target.ids)
#   TURNS      the turn ids (space-separated; default: the first three "edit" turns of the manifest beside or
#              above TURNS_DIR, when it is there - otherwise set TURNS explicitly)
#   PACK       tokenizer pack dir (default: the config's "tokenizer", resolved against INSTALL)
#   INSTALL    the root the config's relative paths resolve against and the engine's cwd (default: the
#              config's "cwd" when absolute, else the caller's directory)
#   OUT        output dir (default: <this script's dir>/out)
#   SPECS      the price arms (default "3 8")
#   SPEC_BURST the burst arms' --spec (default 8)
#   MAXNEW     the burst runs' --max-new (default: each turn's target token count)
#   ENVS       extra KEY=VALUE pairs (space-separated, no spaces inside a value) for every engine run
#   PYTHON     python interpreter (default /opt/llm/saguaro/.venv/bin/python, falling back to python3)
#   PROD_PORT  the production port to refuse (default 5812)
#
# safety: reads CONFIG (and the model/pack/expert-profile it names) and writes only under OUT (plus the trace
# files it names); never writes, signals or binds anything of the production install; never kills a process
# that is not its own engine child.  The engine runs with --session-dir under OUT and without
# --expert-profile-save, so a one-shot run persists nothing of its own outside OUT.
set -u -o pipefail

(( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4) )) \
  || { echo "needs bash >= 4.4 (empty-array expansion under set -u)" >&2; exit 1; }

usage() {
  cat >&2 <<'USAGE'
usage: run.sh <price|burst|dry> BIN MODEL CONFIG PORT
  price  verify-round pricing per turn per --spec arm (SPECS, default "3 8"): ms per round per T
  burst  SAGUARO_BURST_EDIT=0/1 A/B per turn: decode tok/s + greedy-token identity (exit 2 on a difference)
  dry    print every command the two modes would run; run nothing
  the four arguments and every knob (TURNS_DIR, TURNS, PACK, INSTALL, OUT, SPECS, SPEC_BURST,
  MAXNEW, ENVS, PYTHON, PROD_PORT): read the header of this file.
USAGE
}

die()  { echo "FAIL: $*" >&2; exit 1; }
warn() { echo "WARN: $*" >&2; }
say()  { printf '\n== %s ==\n' "$*"; }

MODE=${1:-}
case "$MODE" in price|burst|dry) shift ;; *) usage; exit 1 ;; esac
[ $# -eq 4 ] || { usage; exit 1; }

BIN=${1:-${BIN:-}}
MODEL=${2:-${MODEL:-}}
CONFIG=${3:-${CONFIG:-}}
PORT=${4:-${PORT:-}}
[[ -n $BIN && -n $MODEL && -n $CONFIG && -n $PORT ]] || { usage; exit 1; }

PROD_PORT=${PROD_PORT:-5812}
TURNS_DIR=${TURNS_DIR:-}
TURNS=${TURNS:-}
PACK=${PACK:-}
INSTALL=${INSTALL:-}
SPECS=${SPECS:-"3 8"}
SPEC_BURST=${SPEC_BURST:-8}
MAXNEW=${MAXNEW:-}
ENVS=${ENVS:-}
PYTHON=${PYTHON:-/opt/llm/saguaro/.venv/bin/python}
if [ -x "$PYTHON" ]; then :; else PYTHON=python3; fi
command -v "$PYTHON" >/dev/null 2>&1 || die "no python interpreter (tried $PYTHON and python3)"
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OUT=${OUT:-$HERE/out}

# every path the ENGINE sees must be absolute: its cwd is INSTALL, not the caller's directory
abs() { "$PYTHON" -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"; }
BIN=$(abs "$BIN")
MODEL=$(abs "$MODEL")
OUT=$(abs "$OUT")
[ -n "$TURNS_DIR" ] && TURNS_DIR=$(abs "$TURNS_DIR")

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

# ---- the config: read-only; its args filtered, its paths resolved ---------------------------------------------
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
# relative PACK or a trace/session path under OUT cannot drift between the caller's directory and the engine's.
[ -n "$INSTALL" ] || INSTALL=$CFG_INSTALL
case "$INSTALL" in /*) : ;; *) INSTALL=$(abs "$INSTALL") ;; esac

# PACK: the env wins (resolved against the caller's directory, the way a person means it); otherwise the config's
# "tokenizer", which hangs off the install root.  Either way the engine sees an absolute --pack.
if [ -n "$PACK" ]; then
  case "$PACK" in /*) : ;; *) PACK=$(abs "$PACK") ;; esac
elif [ -n "$CFG_TOK" ]; then
  case "$CFG_TOK" in /*) PACK=$CFG_TOK ;; *) PACK=$(abs "$INSTALL/$CFG_TOK") ;; esac
fi

# what the script replaces or drops; everything else in the config's args passes through unchanged
# (one arg per line - an engine arg is a path or a number, never a newline)
CFG_ARGS_OUT=$("$PYTHON" - "$CONFIG" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
args = list(cfg.get("args") or [])
DROP_VALUE = {"--model", "--native", "--tokens", "--tokens-file", "--max-new", "--spec",
              "--spec-oracle", "--spec-follow", "--spec-corrupt", "--batch", "--slots",
              "--session-dir", "--window-hashes", "--expert-profile-save", "--expert-profile-save-every"}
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

# ---- the turns: burst-replay's edit-heavy set -------------------------------------------------------------------
if [ -z "$TURNS_DIR" ]; then
  if [ "$MODE" = dry ]; then
    warn "TURNS_DIR is not set - no turns to price (a real run needs it)"
  else
    die "TURNS_DIR is not set (burst-replay's turns dir with <id>.hist.ids / <id>.target.ids)"
  fi
fi

count_ids() {   # the id count of a .ids file (commas or whitespace separated)
  "$PYTHON" - "$1" <<'PY'
import re, sys
print(len([x for x in re.split(r"[\s,]+", open(sys.argv[1]).read()) if x]))
PY
}

if [ -z "$TURNS" ] && [ -n "$TURNS_DIR" ]; then
  for m in "$TURNS_DIR/manifest.tsv" "$TURNS_DIR/../manifest.tsv"; do
    if [ -f "$m" ]; then
      TURNS=$("$PYTHON" - "$m" <<'PY'
import sys
ids = []
for line in open(sys.argv[1]):
    f = line.rstrip("\n").split("\t")
    if len(f) < 2:
        continue
    if any(x.strip().lower() == "edit" for x in f):
        ids.append(f[0].strip())
print(" ".join(ids[:3]))
PY
      ) || true
      [ -n "$TURNS" ] && break
    fi
  done
fi
if [ -z "$TURNS" ]; then
  if [ "$MODE" = dry ]; then warn "no turns resolved - set TURNS (three turn ids) or point TURNS_DIR at the manifest"
  else die "no turns resolved - set TURNS (the turn ids) or a manifest beside/above TURNS_DIR with an \"edit\" kind"; fi
fi
read -r -a TURN_IDS <<< "$TURNS"

if [ "$MODE" = dry ]; then
  [ -x "$BIN" ]   || warn "no engine at $BIN"
  [ -f "$MODEL" ] || warn "no model at $MODEL"
  [ -d "$INSTALL" ] || warn "INSTALL $INSTALL does not exist here"
else
  [ -x "$BIN" ]   || die "no engine at $BIN"
  [ -f "$MODEL" ] || die "no model at $MODEL"
  [ -d "$INSTALL" ] || die "INSTALL $INSTALL does not exist (the engine's cwd and the config's relative paths)"
  [ -d "$TURNS_DIR" ] || die "TURNS_DIR $TURNS_DIR does not exist"
  for t in "${TURN_IDS[@]}"; do
    [ -f "$TURNS_DIR/$t.hist.ids" ]   || die "no $TURNS_DIR/$t.hist.ids"
    [ -f "$TURNS_DIR/$t.target.ids" ] || die "no $TURNS_DIR/$t.target.ids"
  done
fi

CHILD=""
on_term() { [ -n "$CHILD" ] && kill "$CHILD" 2>/dev/null; exit 130; }
trap on_term INT TERM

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
    die "$desc failed (exit $rc)"
  fi
  echo "   done in $((SECONDS - t0)) s (engine log: $out)"
}

# the engine command prefix: a clean spec env, the manager's ENVS, the caller's KEY=VALUE assignments (all before
# the binary - env(1) reads NAME=VALUE only up to the command), then the binary, the pack, the config's args
cmd_prefix() {
  RUN_CMD=(env -u SAGUARO_SPEC_T_CYCLE -u SAGUARO_SPEC_TRACE -u SAGUARO_SPEC_COST)
  local kv
  for kv in $ENVS; do RUN_CMD+=("$kv"); done
  RUN_CMD+=("$@")
  RUN_CMD+=("$BIN")
  [ -n "$PACK" ] && RUN_CMD+=(--pack "$PACK")
  [ ${#CFG_ARGS[@]} -gt 0 ] && RUN_CMD+=("${CFG_ARGS[@]}")
}

print_cmd() { printf '%q ' "${RUN_CMD[@]}"; printf '\n'; }

# ---- the plan: one list of runs, printed by dry, executed by price/burst ---------------------------------------
plan_price() {
  local t s n cycle
  for t in "${TURN_IDS[@]}"; do
    for s in $SPECS; do
      [[ $s =~ ^[0-9]+$ ]] || die "SPECS entries must be integers (got '$s')"
      n=$(count_ids "$TURNS_DIR/$t.target.ids" 2>/dev/null || echo 16)
      cycle=$(seq -s, 1 "$(( s < 8 ? s : 8 ))")
      cmd_prefix SAGUARO_BURST_EDIT=0 SAGUARO_SPEC_T_CYCLE="$cycle" SAGUARO_SPEC_TRACE="$OUT/trace-$t-spec$s.txt"
      RUN_CMD+=(--native "$MODEL" --tokens-file "$TURNS_DIR/$t.hist.ids"
                --spec-oracle "$TURNS_DIR/$t.target.ids" --spec-follow "$TURNS_DIR/$t.target.ids"
                --spec "$s" --max-new "$n" --session-dir "$OUT/sessions")
      if [ "$MODE" = dry ]; then
        printf '# price: turn %s --spec %s (oracle %s tokens)\n' "$t" "$s" "$n"
        print_cmd
      else
        run_cmd "price: turn $t --spec $s (T_CYCLE=$cycle, max-new $n)" \
                "$OUT/run-$t-spec$s.out" "$OUT/run-$t-spec$s.err"
        report_price "$t" "$s"
      fi
    done
  done
}

plan_burst() {
  local t arm n
  for t in "${TURN_IDS[@]}"; do
    if [ -n "$MAXNEW" ]; then n=$MAXNEW
    else n=$(count_ids "$TURNS_DIR/$t.target.ids" 2>/dev/null || echo 16); fi
    for arm in 0 1; do
      cmd_prefix SAGUARO_BURST_EDIT=$arm
      RUN_CMD+=(--native "$MODEL" --tokens-file "$TURNS_DIR/$t.hist.ids"
                --spec "$SPEC_BURST" --max-new "$n" --session-dir "$OUT/sessions")
      if [ "$MODE" = dry ]; then
        printf '# burst: turn %s SAGUARO_BURST_EDIT=%s (--spec %s, max-new %s)\n' "$t" "$arm" "$SPEC_BURST" "$n"
        print_cmd
      else
        run_cmd "burst: turn $t SAGUARO_BURST_EDIT=$arm (--spec $SPEC_BURST, max-new $n)" \
                "$OUT/run-$t-burst$arm.out" "$OUT/run-$t-burst$arm.err"
      fi
    done
    [ "$MODE" = dry ] || report_burst "$t" "$n"
  done
}

# ---- the readouts ------------------------------------------------------------------------------------------------
report_price() {   # the engine's own figures + a per-T table from the trace file
  local t=$1 s=$2 out="$OUT/run-$1-spec$2.out" wc_line
  local trace="$OUT/trace-$t-spec$s.txt"
  wc_line=$(grep -m1 '^window cost' "$out" 2>/dev/null)
  if [ -z "$wc_line" ]; then
    warn "turn $t --spec $s: the engine printed no \"window cost\" line - last of $out:"
    tail -20 "$out" >&2
    die "turn $t --spec $s: no window-cost figure (did the spec loop run? --spec needs the residency table)"
  fi
  echo "$wc_line"
  if [ -s "$trace" ]; then
    printf '   %-3s %-7s %-9s %-9s %-9s\n' "T" "rounds" "mean_ms" "min_ms" "max_ms"
    awk '{tt = $1 + 0; ms = $4 + 0; n[tt]++; s[tt] += ms
          if (!(tt in mn) || ms < mn[tt]) mn[tt] = ms
          if (!(tt in mx) || ms > mx[tt]) mx[tt] = ms}
         END {for (tt in n) printf "%d %d %.2f %.2f %.2f\n", tt, n[tt], s[tt] / n[tt], mn[tt], mx[tt]}' "$trace" \
      | sort -n | while read -r tt nn amn amin amax; do
          printf '   %-3s %-7s %-9s %-9s %-9s\n' "$tt" "$nn" "$amn" "$amin" "$amax"
          printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$t" "$s" "$tt" "$nn" "$amn" "$amin" "$amax" >> "$OUT/price-summary.tsv"
        done
    echo "   (the table counts every timed round; the engine's own mean above excludes each width's first round)"
  else
    warn "turn $t --spec $s: the trace file $trace is empty (no timed rounds?)"
  fi
}

report_burst() {
  local t=$1 f0="$OUT/run-$1-burst0.out" f1="$OUT/run-$1-burst1.out"
  local o0 o1 d0 d1 identical first
  o0=$(sed -nE 's/^output  :[[:space:]]*//p' "$f0" | head -1)
  o1=$(sed -nE 's/^output  :[[:space:]]*//p' "$f1" | head -1)
  [ -n "$o0" ] || { tail -20 "$f0" >&2; die "turn $t burst0: no output line"; }
  [ -n "$o1" ] || { tail -20 "$f1" >&2; die "turn $t burst1: no output line"; }
  d0=$(awk '$1 == "decode" {print $2, $5, $8; exit}' "$f0")
  d1=$(awk '$1 == "decode" {print $2, $5, $8; exit}' "$f1")
  [ -n "$d0" ] || { tail -20 "$f0" >&2; die "turn $t burst0: no decode figure"; }
  [ -n "$d1" ] || { tail -20 "$f1" >&2; die "turn $t burst1: no decode figure"; }
  if [ "$o0" = "$o1" ]; then
    identical=yes
  else
    identical=no
    first=$(awk -va="$o0" -vb="$o1" 'BEGIN {
        n = split(a, x, " "); m = split(b, y, " ")
        for (i = 1; i <= n && i <= m; i++) if (x[i] != y[i]) { printf "token %d: arm0=%s arm1=%s", i, x[i], y[i]; exit }
        if (n != m) printf "lengths differ: arm0=%d arm1=%d", n, m
    }')
    warn "turn $t: the greedy tokens DIFFER ($first) - the burst-a identity claim is falsified on this turn"
  fi
  echo "   burst0: $d0   burst1: $d1   (tokens ms tok/s)"
  echo "   greedy tokens identical: $identical"
  printf '%s\t%s\t%s\t%s\t%s\n' "$t" "0" "${d0%% *}" "$(echo "$d0" | awk '{print $2}')" "$(echo "$d0" | awk '{print $3}')" >> "$OUT/burst-summary.tsv"
  printf '%s\t%s\t%s\t%s\t%s\n' "$t" "1" "${d1%% *}" "$(echo "$d1" | awk '{print $2}')" "$(echo "$d1" | awk '{print $3}')" >> "$OUT/burst-summary.tsv"
  printf '%s\t%s\n' "$t" "$identical" >> "$OUT/burst-identity.tsv"
  [ "$identical" = yes ] || BURST_DIFF=1
}

# ---- go ----------------------------------------------------------------------------------------------------------
if [ "$MODE" != dry ]; then
  mkdir -p "$OUT" "$OUT/sessions" || die "cannot create $OUT"
  : > "$OUT/price-summary.tsv"
  : > "$OUT/burst-summary.tsv"
  : > "$OUT/burst-identity.tsv"
fi

BURST_DIFF=0
case "$MODE" in
  price) plan_price ;;
  burst) plan_burst ;;
  dry)
    printf '# dry run: nothing is executed, nothing is written.  turns: %s\n' "${TURN_IDS[*]:-none}"
    printf '# BIN=%s MODEL=%s CONFIG=%s PORT=%s INSTALL=%s PACK=%s OUT=%s\n' "$BIN" "$MODEL" "$CONFIG" "$PORT" "$INSTALL" "${PACK:-<engine default>}" "$OUT"
    printf '# price arms: %s   burst spec: %s\n' "$SPECS" "$SPEC_BURST"
    plan_price
    plan_burst
    ;;
esac

if [ "$MODE" = price ] && [ -s "$OUT/price-summary.tsv" ]; then
  say "ms per round per T, averaged over the turns (the per-turn table means; the engine's own line excludes each width's first round)"
  awk -F'\t' '{sum[$3 "|" $2] += $5; cnt[$3 "|" $2]++; specs[$2] = 1}
              END {
                ns = 0
                for (s in specs) sp[++ns] = s
                for (i = 1; i < ns; i++)
                  for (j = i + 1; j <= ns; j++)
                    if (sp[i] + 0 > sp[j] + 0) { tmp = sp[i]; sp[i] = sp[j]; sp[j] = tmp }
                printf "   %-4s", "T"
                for (i = 1; i <= ns; i++) printf " spec%-9s", sp[i]
                printf "\n"
                for (t = 1; t <= 8; t++) {
                  row = ""
                  for (i = 1; i <= ns; i++) {
                    k = t "|" sp[i]
                    row = row (k in sum ? sprintf(" %-10.2f", sum[k] / cnt[k]) : sprintf(" %-10s", "-"))
                  }
                  if (row ~ /[0-9]/) printf "   T%-3s%s\n", t, row
                }
              }' "$OUT/price-summary.tsv"
  echo "   full figures: $OUT/price-summary.tsv (turn, spec, T, rounds, mean_ms, min_ms, max_ms)"
fi

if [ "$MODE" = burst ] && [ -s "$OUT/burst-identity.tsv" ]; then
  say "burst-a verdict"
  column -t "$OUT/burst-identity.tsv" 2>/dev/null || cat "$OUT/burst-identity.tsv"
  if [ "$BURST_DIFF" = 0 ]; then
    echo "PASS: every turn's greedy tokens are identical with SAGUARO_BURST_EDIT on vs off"
  else
    echo "FAIL: at least one turn's greedy tokens differ (see the warnings above)"
    exit 2
  fi
fi