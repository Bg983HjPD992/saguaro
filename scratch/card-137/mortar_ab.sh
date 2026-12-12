#!/usr/bin/env bash
# scratch/card-137/mortar_ab.sh - the mortar variant of the card-137 batch (PLAN-card-prep-137 step 2): the
# gfx12 rows on mortar's RX 9070 XT (HIP build), port 8091, the short-run shape.
#
# Why a variant: mangonel's cards are shared with the live web UI, so the common batch keeps each arm under
# five minutes there; mortar's box runs the `saguaro` service beside the test copies, so the variant (1) takes
# port 8091 (the plan's; the common batch's default is 8092), (2) defaults the cases to the short set (the
# 100K read is opt-in with --full), and (3) prints the box's standing rules before it starts anything.
#
# The mortar test protocol the plan names lives in /data/llm/AGENTS.md, which is OUTSIDE this worktree and was
# NOT read (the run rules: nothing outside the worktree is read, listed or written). What this script carries
# instead is the in-tree record of the same box's rules:
#   * docs/RELEASE-CHECKS.md's mortar rows: the beta install runs beside production; production (the `saguaro`
#     service) is stopped only if it was active and is ALWAYS restored; the cards are claimed with a
#     `CLAIM release-gate: <ref> <date>` line in the host's /tmp/gpu-status during the model steps;
#   * tools/card_tests/mortar_pressure.sh's shape: the test copy carries its own port, its own --session-dir,
#     its own engine log and no api_key - everything it writes lands under its --out folder and nothing of the
#     live box's config, log or sessions is touched (cardrun.test_config enforces it and refuses a start that
#     would write into the install).
# The manager's own claim/hold steps for the card window are his; this script only refuses to run where the
# in-tree tools would.
#
#   SAGUARO_TEST_EXE=<HIP build> CFG=/path/to/<model>.json ./scratch/card-137/mortar_ab.sh [--ports gfx12-defaults,df2-qwen4] [--reps 2] [--full] [--dry-run]
#
# env: CFG (the run config; required), PORT (default 8091), OUT (default scratch/card-137/out-mortar),
#      ARMS/PASS-THROUGH flags go to card_ab.py. Needs the box's HIP build named by SAGUARO_TEST_EXE.
set -u -o pipefail

CFG=${CFG:-}
PORT=${PORT:-8091}
OUT=${OUT:-scratch/card-137/out-mortar}
CASES="solo,two_chats,read30k,returning,edit"     # the short set; --full adds read100k
FULL=0
EXTRA=()
while [ $# -gt 0 ]; do
    case "$1" in
        --cfg) CFG=${2:?--cfg wants a path}; shift 2 ;;
        --full) FULL=1; shift ;;
        --dry-run) EXTRA+=(--dry-run); shift ;;
        *) EXTRA+=("$1"); shift ;;
    esac
done
[ -n "$FULL" ] && [ "$FULL" = 1 ] && CASES="$CASES,read100k"
if [ -z "$CFG" ]; then
    echo "mortar_ab: CFG (the run config JSON) is required - e.g. CFG=/path/to/saguaro-qwen4-hip.json" >&2
    exit 2
fi
[ -f "$CFG" ] || { echo "mortar_ab: no such config: $CFG" >&2; exit 2; }

echo "mortar_ab: the box's standing rules (docs/RELEASE-CHECKS.md's mortar rows):"
echo "  - the test copies run on :$PORT with their own session dirs and logs under $OUT (cardrun); the live"
echo "    box's config, log and sessions are only read, never written (a start that would write into the"
echo "    install is refused before it begins);"
echo "  - production is the \`saguaro\` service: this script does NOT stop or start it - the manager's card"
echo "    window claims the box (his CLAIM line in /tmp/gpu-status) and restores production after;"
echo "  - the mortar test protocol section of /data/llm/AGENTS.md was not readable from this worktree (the run"
echo "    rules); the manager runs his protocol's claim steps around this."
[ -z "${SAGUARO_TEST_EXE:-}" ] && echo "mortar_ab: WARNING - SAGUARO_TEST_EXE is not set: the config's own exe" \
    "would run, and no row can be read as the candidate's (cardrun's rule)."

exec /usr/bin/env python3 "$(dirname "$0")/card_ab.py" "$CFG" --port "$PORT" --out "$OUT" --host mortar \
    --cases "$CASES" "${EXTRA[@]}"