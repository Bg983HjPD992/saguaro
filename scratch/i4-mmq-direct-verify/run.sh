#!/usr/bin/env bash
# scratch/i4-mmq-direct-verify/run.sh - the manager's card script for issue #4's SAGUARO_MMQ_DIRECT verdict on the
# 2x P40 layer split (Qwen4 Q8_0, --spec 3), the follow-up to tools/card_tests/p40_sweep.sh's 1.3.4 row: read@8K
# +6.4 % but decode -4 % in EVERY pair (dec@0 -4.1 %, dec@8K -3.8 %, dec@30K -0.7 % SIGN-SPLIT), greedy identical
# 5/5 (issue #4's comment 7498378448).
#
# WHAT THE TASK FOUND (the code reading behind this script - REPORT-i4-mmq-direct-verify.md):
#   * decode's draft-verify windows never take the MMQ-direct path.  The verify window's and the MTP drafter's
#     experts run on the grouped kernels over the cache slots' heads (engines/qfn/src/core/verify.cpp:2344-2357
#     native_expert_grouped / moe_grouped_s2, mtp.cpp:1294), and neither file launches MMQ; no MMQ Context::run
#     call site is on the decode side - they are the prompt engine's (seven in prefill.cpp's chunk walk /
#     layer-split stage paths: :2215/:5438/:5450/:5517/:5528/:5782/:5811, and gemm.cu:1565's HIP-only
#     native_mmq behind the separate SAGUARO_DENSE_MMQ switch) plus the bench/parity harnesses; SAGUARO_MMQ_DIRECT
#     is read once (direct_mode(), moe_mmq.cu:710) and nothing on the decode side reads it.  The 5/5 identity
#     gate agrees.
#   * what =1 costs decode is the expert cache, not arithmetic: the pointer-table MMQ's two libraries
#     (strata_kq + strata_kq_tab) are opened on every GPU before the expert cache is sized
#     (mmq_kq_loader.cpp:73-107/145, via tab_fits inside mmq_plan() - a =1-only caller - first built during the
#     startup sizing - generate.cpp:5703/7644, before the caches open at 7841/8066), and their device code is
#     EAGER VRAM every model would lose (engines/qfn/CMakeLists.txt:104-112: ~36-38 MiB a GPU for the nine
#     instances).  The =0 arm on a Q8_0 model opens NEITHER library, so the sweep's =0-vs-=1 A/B compared two
#     DIFFERENT cache sizes: the on arm's decode streams experts it would have held, which is the -4 %.  =2 is
#     the cache-fair reference ONLY on a model that asks the K-quant format (there kq_ok() -> available() opens
#     both libraries with or without the switch); on a no-K-quant model (Q8_0 included) =2 opens neither -
#     tab_fits is called only at =1 - so the =2 arm sizes the SAME cache as =0 and the =0-vs-=1 cache lines are
#     the mechanism's evidence there (the summary below flags that case).
#
# WHAT THIS SCRIPT RUNS: p40_sweep.sh with TWO rows against the switch's documented off value (=0):
#     SAGUARO_MMQ_DIRECT=1   (the pointer table: read win + cache cost)
#     SAGUARO_MMQ_DIRECT=2   (the guard + the gather: a cache-fair control on a K-quant model, on a no-K-quant
#                             one a =0 repeat plus the 256 B/slot guard - ~0.008 % of a slot; the summary flags
#                             which this box is)
#   measuring dec@0 and dec@8K and the 8K read (CONTEXTS="0 8192", READ_CTX=8192; the 30K context is dropped -
#   it was the SIGN-SPLIT column and it dominates the wall time), plus the sweep's own NOISE arm, identity gate
#   and card-state pairing.  After the table it prints a per-arm summary taken from each run's engine log: the
#   library/guard/direct-layer lines and the expert cache's slot count per card - the mechanism's evidence.
#
#   THE VERDICT THE TABLE GIVES (the CACHE lines are the mechanism's evidence):
#     * =1 arm's cache smaller than =0's (the libraries' device code), =1's decode delta ~ -4 % and its read
#       delta ~ +6 %: the decode loss is the cache the libraries cost, the read win is the arithmetic.  On a
#       K-quant model the =2 row confirms it (=2's cache = =1's < =0's, =2's decode delta ~= =1's, read ~= 0);
#       on a no-K-quant model =2 sizes the SAME cache as =0 and says nothing - the summary flags that.  The
#       switch is exact either way; on THIS box the trade is real and the sm_61 table stays without it
#       (nv_defaults.cpp's mj == 6 && mn == 1 entry) unless the read win is wanted at the decode cost.
#     * =1 and =0 arms' cache lines EQUAL while their decode deltas differ: the cache theory is wrong - stop
#       and re-read (the identity gate should still be identical; a DIFFERS row ends the question on its own).
#     * =1 and =2 arms' cache lines differ from each other on a K-quant model: the arms did not size the same
#       cache (a library failed to open on one arm - its log line says which); rerun those pairs before
#       trusting the row.
#
#   CFG=/path/to/saguaro-qwen4-2xp40.json ./scratch/i4-mmq-direct-verify/run.sh
#   CFG=... PAIRS=3 ./scratch/i4-mmq-direct-verify/run.sh --warm        # p40_sweep.sh's flags pass through:
#   CFG=... ./scratch/i4-mmq-direct-verify/run.sh --report-only --out DIR   # --out/--out-inside/--pairs/--warm/
#   CFG=... ./scratch/i4-mmq-direct-verify/run.sh --check-only             # --lock-clocks/--report-only/
#                                                                            # --dry-run/--check-only
#   Env: SPECS (default "SAGUARO_MMQ_DIRECT=1,SAGUARO_MMQ_DIRECT=2"), CONTEXTS (default "0 8192"), READ_CTX
#   (default 8192), OUT (the run's folder, same as --out); everything p40_sweep.sh reads passes through
#   (PAIRS, PORT, PYTHON, SWAP_URL, IDLE_OK, ALLOW_OTHER_GPU, FRESH, TABLE, QFN_BUILD, READY_S, DECODE,
#   OUT_INSIDE).
#
# Host class: P40 sm_61, the config's own `gpu` list (the split is the unit under measurement - p40_sweep.sh's
# card guard checks every card).  The script changes nothing on the card itself (p40_sweep.sh: nvidia-smi is
# READ; --lock-clocks is the opt-in exception).  Production first: the llama-swap gate runs before every run
# (SWAP_URL= to say the box has none).  Never run this where the cards serve other work.
set -u -o pipefail

SELF=$(dirname "${BASH_SOURCE[0]}")
ROOT_DIR=$(cd "$SELF/../.." && pwd) || exit 1
SWEEP="$ROOT_DIR/tools/card_tests/p40_sweep.sh"
[ -f "$SWEEP" ] || { echo "FAIL: $SWEEP is not there - run this from the checkout's scratch/" >&2; exit 1; }

CFG_SRC=${CFG:-}
[ -n "$CFG_SRC" ] || { echo "usage: CFG=/path/to/saguaro-<model>.json $0 [p40_sweep.sh flags]   (see the header)"; exit 1; }
[ -f "$CFG_SRC" ] || { echo "FAIL: no config at $CFG_SRC" >&2; exit 1; }

SPECS=${SPECS:-SAGUARO_MMQ_DIRECT=1,SAGUARO_MMQ_DIRECT=2}
[ -n "$SPECS" ] || { echo "FAIL: SPECS is empty - it names the rows to sweep (NAME=value,...)" >&2; exit 1; }
export CONTEXTS=${CONTEXTS:-"0 8192"}
export READ_CTX=${READ_CTX:-8192}

# --out is taken out of the arguments so the summary below knows the folder; everything else passes through.
# The OUT env var is honored the same way (a caller that exports it gets the same folder the sweep writes to).
# The default mirrors p40_sweep.sh's (HOME-safe: a systemd-run unit has none), so a run this script starts is
# always in a folder this script can find again.
OUT=${OUT:-}
OUT_SET=0
ARGS=()
DRY=0; REPORT_ONLY=0; CHECK_ONLY=0
while [ $# -gt 0 ]; do
    case "$1" in
        --out) OUT=${2:?--out wants a folder}; OUT_SET=1; ARGS+=("$1" "$2"); shift 2 ;;
        --dry-run) DRY=1; ARGS+=("$1"); shift ;;
        --report-only) REPORT_ONLY=1; ARGS+=("$1"); shift ;;
        --check-only) CHECK_ONLY=1; ARGS+=("$1"); shift ;;
        *) ARGS+=("$1"); shift ;;
    esac
done
if [ "$OUT_SET" = 0 ] && [ -n "$OUT" ]; then
    ARGS+=(--out "$OUT")
    OUT_SET=1
fi
if [ "$REPORT_ONLY" = 1 ] && [ "$OUT_SET" = 0 ]; then
    echo "FAIL: --report-only needs --out DIR (or OUT=DIR) naming the finished run's folder - without one the" >&2
    echo "      script would compute a fresh empty folder and the sweep would find no runs.jsonl to summarise" >&2
    exit 1
fi
if [ "$OUT_SET" = 0 ]; then
    OUT=${XDG_CACHE_HOME:-${HOME:-/var/tmp}/.cache}/saguaro-sweep/i4-mmq-$(date -u +%Y%m%d-%H%M%S)
    ARGS+=(--out "$OUT")
fi

echo "== i4-mmq-direct-verify: the SAGUARO_MMQ_DIRECT verdict on the split"
echo "   rows: $SPECS   (each against its documented off value 0)   contexts: $CONTEXTS   read: $READ_CTX"
echo "   the =1 row is the sweep's original A/B (arithmetic + cache cost); the =2 row is the cache-fair control"
echo "   on a model that asks the K-quant format - on a no-K-quant model (Q8_0 included) =2 opens no libraries"
echo "   and sizes the same cache as =0, so the =0-vs-=1 cache lines are the evidence (the summary flags it)"
echo "   out: $OUT"

bash "$SWEEP" --only "$SPECS" ${ARGS[@]+"${ARGS[@]}"}
RC=$?

# ---- the summary: the cache and the switch, per arm, from each run's own engine log ------------------------------
if [ "$DRY" = 1 ] || [ "$CHECK_ONLY" = 1 ]; then
    exit $RC
fi
if [ ! -f "$OUT/runs.jsonl" ]; then
    [ "$REPORT_ONLY" = 1 ] && echo "NOTE: no runs.jsonl under $OUT - nothing to summarise" >&2
    exit $RC
fi

PYTHON=${PYTHON:-python3}
"$PYTHON" - "$OUT" <<'PY'
import json, os, re, sys
from collections import OrderedDict

out = sys.argv[1]
cfg_dir = os.path.join(out, "cfg")
# engine-<idx>-<pair>-<arm>.log; the --warm passes' engine-warm-*.log are not runs
pat = re.compile(r"^engine-(\d+)-(\d+)-(\w+)\.log$")
RE_LIB = re.compile(r"pointer-table K-quant prompt kernels from (\S+) \(SAGUARO_MMQ_DIRECT=(\d+)\)")
RE_LIBFAIL = re.compile(r"SAGUARO_MMQ_DIRECT=\d+: (\S+ (?:not found|is from another engine version|did not start))")
RE_IGNORED = re.compile(r"SAGUARO_MMQ_DIRECT=(\d+) is ignored")
RE_GUARD = re.compile(r"\+(\d+) B guard per sized slot \(SAGUARO_MMQ_DIRECT\)")
RE_DIRECT = re.compile(r"prompt MMQ reads resident experts in place \(SAGUARO_MMQ_DIRECT=1\): (\d+) of (\d+) layers")
RE_STAGE = re.compile(r"layer split: CUDA(\d+) runs layers \d+-\d+, expert cache (\d+) slots \(([\d.]+) GiB\)")
RE_MAIN = re.compile(r"expert cache auto: [\d.]+ GiB free, (\d+) MiB reserved.*?-> (\d+) slots")
RE_TILE = re.compile(r"llama.cpp's MMQ has no tile for (\S+)")

runs = []
if os.path.isdir(out):
    for fn in sorted(os.listdir(out)):
        m = pat.match(fn)
        if not m:
            continue
        idx, pair, arm = m.groups()
        text = open(os.path.join(out, fn), encoding="utf-8", errors="replace").read()
        val = "(unset)"
        cf = os.path.join(cfg_dir, "run%s-%s-%s.json" % (idx, pair, arm))
        if os.path.isfile(cf):
            try:
                val = (json.load(open(cf, encoding="utf-8")).get("env") or {}).get("SAGUARO_MMQ_DIRECT", "(unset)")
            except Exception:
                val = "(unreadable cfg)"
        g = lambda rx: rx.search(text)                      # noqa: E731
        caches = sorted(set(RE_STAGE.findall(text)))
        if not caches:
            mm = RE_MAIN.search(text)
            caches = [("0", mm.group(2), "-")] if mm else []
        gd = RE_GUARD.search(text)
        dr = RE_DIRECT.search(text)
        runs.append({
            "idx": idx, "pair": pair, "arm": arm, "val": val,
            "lib": (RE_LIB.search(text).group(1) if g(RE_LIB) else None),
            "libfail": (RE_LIBFAIL.search(text).group(1) if g(RE_LIBFAIL) else None),
            "ignored": (RE_IGNORED.search(text).group(1) if g(RE_IGNORED) else None),
            "guard": (gd.group(1) + " B" if gd else ("uniform, no guard" if "uniform expert slots, no guard" in text else "none")),
            "direct": ("%s of %s layers" % (dr.group(1), dr.group(2)) if dr else "-"),
            "caches": caches,
            "tile": (RE_TILE.search(text).group(1) if g(RE_TILE) else None),
        })

if not runs:
    print("(no engine logs under %s: nothing to summarise)" % out)
    sys.exit(0)

groups = OrderedDict()
for r in runs:
    groups.setdefault((r["val"], r["arm"]), []).append(r)

# the cache's slot counts per card: the VARIES flag and the =2-vs-=0 check below compare THESE, so one run
# logging the cache in the other line's format (or a different GiB rounding) cannot flag a varying cache alone
sig = lambda cs: tuple(sorted(n for _, n, _ in cs))        # noqa: E731

print()
print("== the cache and the switch, per arm (the mechanism's evidence: the on arms' cache vs the off arms')")
bad = False
for (val, arm), rs in groups.items():
    if rs[0]["libfail"]:
        lib = "FAILED: " + rs[0]["libfail"]
    elif rs[0]["lib"]:
        lib = rs[0]["lib"]
    else:
        lib = "none"
    caches = rs[0]["caches"]
    vary = any(sig(r["caches"]) != sig(caches) for r in rs[1:])
    cs = ", ".join("CUDA%s %s slots (%s GiB)" % (c, n, g) for c, n, g in caches) or "(no cache line)"
    print("  SAGUARO_MMQ_DIRECT=%-8s %-3s arm, %d run(s): libraries %s | guard %s | direct %s | cache %s%s"
          % (val, arm, len(rs), lib, rs[0]["guard"], rs[0]["direct"], cs,
             "  <== VARIES ACROSS THIS ARM'S RUNS" if vary else ""))
    for r in rs:
        if r["ignored"]:
            print("      pair %s: this build has no pointer-table MMQ - the arm ran the =0 path" % r["pair"])
        if r["tile"]:
            print("      pair %s: llama.cpp's MMQ has no tile for %s on this card - MMQ (and the switch) is a no-op for it"
                  % (r["pair"], r["tile"]))
    if vary or rs[0]["libfail"]:
        bad = True
# =2 opened no library and sized the same cache as the =0 arm: this model asks no K-quant format (tab_fits, the
# open_lib trigger, is a =1-only caller), so the =2 A/B is void on it - not a failure, nothing flagged.  The
# sweep's arms are named off/on for every spec, so the =0 arm's runs sit in the ("0", "off") group.
r2, r0 = groups.get(("2", "on")), groups.get(("0", "off"))
if r2 and r0 and not any(r["lib"] for r in r2) and sig(r2[0]["caches"]) == sig(r0[0]["caches"]):
    print("  SAGUARO_MMQ_DIRECT=2 on arm: no libraries opened and the same cache as the =0 arm - this")
    print("    model asks no K-quant format, so =2 adds nothing over =0 here (the =2 A/B is void on it):")
    print("    read the =1-vs-=0 cache lines instead.  (On a K-quant model =2 opens the libraries and IS")
    print("    the cache-fair reference.)")
print()
print("  read the rows against the table above:")
print("    the mechanism's evidence is the CACHE lines: =1's smaller than =0's by the libraries' device code,")
print("    with =1's decode delta ~ -4 % and its read delta ~ +6 % - the decode loss is the cache the libraries")
print("    cost, the read win is the arithmetic: exact either way, and the trade is the box's to make.")
print("    =1 and =0 arms' cache lines EQUAL while their decode deltas differ: the cache theory is wrong - stop")
print("    and re-read the engine's decode path (the identity gate should still read identical).")
print("    on a K-quant model the =2 row confirms it (=2's cache = =1's < =0's, decode delta ~= =1's, read")
print("    delta ~= 0); on a no-K-quant model =2 sizes = =0's and says nothing (flagged above).")
sys.exit(1 if bad else 0)
PY
SUM_RC=$?
if [ "$SUM_RC" != 0 ] && [ "$RC" = 0 ]; then
    echo "NOTE: the summary above flags the arms (a cache that varies, or a library that failed to open): trust the" >&2
    echo "      table only for the arms whose lines agree; rerun the flagged pairs before the verdict." >&2
fi
exit $RC
