#!/usr/bin/env python3
# tools/qfn/gguf_ref.py - the BF16 model's own next-token distributions on the frozen KL prompt set, produced on the
# CPU through llama.cpp and stored as a tools/qfn/kl.py reference directory - the same logpos.tsv / first.<k> /
# meta.json shapes tools/qfn/bf16_ref.py writes, so kl.py compare scores engine runs against it unchanged (the
# "bf16_reference" mode).  This is the llama.cpp route of PLAN-bf16-ref-llamacpp: bf16_ref.py's transformers path
# never finished one 9,485-token prompt in an hour on mangonel's CPU (ref/probe.log - causal_conv1d and
# chunk_gated_delta_rule fall back to pure PyTorch there, the fast kernels being CUDA/Triton only); llama.cpp runs
# this architecture (qwen4exp) with its own CPU kernels (ggml_gated_delta_net_ext, the QSA indexer), so the same
# reference is a batched prefill of each prompt's head plus one decode per scored tail position.
#
# The weights: a BF16 GGUF of Qwen/Qwen4-35B-A3B (Qwen, Apache 2.0), converted from the BF16 safetensors with
# llama.cpp's convert_hf_to_gguf.py (conversion/qwen4exp.py registers Qwen4MoeForCausalLM).  This tool never
# downloads or converts them - --gguf names a GGUF that already exists.  The dump itself is tools/qfn/gguf_ref_dump.cpp
# (a small llama.cpp-based dumper, CPU only): this script writes its manifest, runs it, and formats its raw
# per-position logits into the reference directory with bf16_ref.py's own logpos_row - so the format is byte-for-byte
# what bf16_ref.py produces and kl.py reads it without change.
#
# usage: gguf_ref.py --gguf FILE.gguf --out DIR [--set tools/qfn/kl-set-qwen4.json] [--only a,b] [--cap N]
#                    [--dumper PATH] [--threads N] [--dry-run]
#   --dry-run  prints the plan (prompts, positions, the GGUF and dumper checks) and touches nothing else
#   --only     a comma list of prompt names (a timing probe of some prompts)
#   --cap      score only the last N tail positions per prompt (a timing probe; meta.json says so, and kl.py compare
#              intersects the positions both sides have, so a capped reference still compares)
#   --dumper   the gguf_ref_dump binary (default $GGUF_REF_DUMP, else <repo>/scratch/gguf_ref_dump)
#   --threads  the dumper's threads (default: every core)
#
# output: a kl.py run directory - logpos.tsv (the engine's window_logprobs format, verify.cpp: the position, its
# target, the target's log-probability, the top token and its log-probability, whether they agree, the <|im_end|>
# log-probability, the target's without that mass, then topk `id:logprob` columns), first.<k> (the raw float32
# full-vocabulary logits after the whole prompt, position n-1 - SAGUARO_DUMP_FIRST_LOGITS' meaning), and meta.json
# carrying "bf16_reference": true - written first (marked "partial": true) and re-written after every prompt,
# finalized at the end, so a crash mid-run leaves a directory whose meta.json describes exactly what its logpos.tsv
# and first.<k> hold.  Score any engine run against it with
#   kl.py compare <this dir> <engine run dir> ...
#
# The dump: one llama.cpp pass per prompt - the head (ids[0 .. n-keep-1]) prefilled for its KV only, then the last
# keep = cap+1 positions decoded one at a time with logits after every one (tools/qfn/gguf_ref_dump.cpp).  The KV
# and the model's recurrent state are cleared between prompts, so each prompt is scored independently.  Positions are
# the token indices of the prompt, so a run's rows line up by key (the engine's split: positions n-1-cap .. n-2,
# target ids[p+1]).
#
# THREADS: --threads defaults to os.cpu_count(), which OVERCOUNTS on a box with a CPU quota - mangonel reports 40
# (nproc) but its cgroup quota is ~20 cores (ref/probe.log: the transformers run got 2030% CPU with --threads 40).
# Oversubscribing the quota thrashes catastrophically (measured on the tiny synthetic: <=20 threads 0.3-0.5 s, 32
# threads 41 s, 40 threads times out).  Pass --threads at or below the box's quota (on mangonel, ~20).
import argparse, json, os, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from bf16_ref import load_set, logpos_row   # noqa: E402  the proven row writer + set loader, same directory

GGUF_MAGIC = b"GGUF"
DUMP_BUILD = ("g++ -O2 -std=c++17 -I <llama.cpp>/include -I <llama.cpp>/ggml/include tools/qfn/gguf_ref_dump.cpp "
              "-o scratch/gguf_ref_dump <llama.cpp>/build/bin/libllama.so <llama.cpp>/build/bin/libggml.so "
              "<llama.cpp>/build/bin/libggml-base.so <llama.cpp>/build/bin/libggml-cpu.so -lm -pthread "
              "-Wl,-rpath,<llama.cpp>/build/bin")


def gguf_check(path):
    """The BF16 GGUF's file: it exists, is non-empty, and carries the GGUF magic.  None of this is downloaded or
    converted - the file must already be there."""
    p = pathlib.Path(path)
    if not p.is_file():
        return False, f"{p}: no such GGUF file"
    if p.stat().st_size == 0:
        return False, f"{p}: empty"
    with p.open("rb") as f:
        if f.read(4) != GGUF_MAGIC:
            return False, f"{p}: not a GGUF (no GGUF magic)"
    return True, f"{p}: {p.stat().st_size / 1e9:.1f} GB GGUF"


def dumper_path(a):
    """The gguf_ref_dump binary: --dumper, else $GGUF_REF_DUMP, else <repo>/scratch/gguf_ref_dump."""
    if a.dumper:
        return pathlib.Path(a.dumper)
    env = os.environ.get("GGUF_REF_DUMP")
    if env:
        return pathlib.Path(env)
    return ROOT / "scratch" / "gguf_ref_dump"


def cmd_ref(a):
    st, prompts = load_set(a.set, a.only)
    topk = st.get("topk", 64)
    extra_id = st.get("im_end")
    ok, why = gguf_check(a.gguf) if a.gguf else (False, "--gguf not given")
    dump = dumper_path(a)
    dump_ok = dump.is_file() and os.access(dump, os.X_OK)
    # the plan: keep = cap+1 rows per prompt (the scored tail plus the last one, first.<k>'s logits)
    keeps = [(min(a.cap, pr["scored"]) if a.cap else pr["scored"]) + 1 for pr in prompts]
    total_ids = sum(len(pr["ids"]) for pr in prompts)
    total_pos = sum(k - 1 for k in keeps)
    print(f"set: {a.set} ({len(prompts)} prompts, {total_ids} tokens, {total_pos} scored positions, "
          f"topk {topk}, im_end {extra_id})")
    for pr, keep in zip(prompts, keeps):
        print(f"  {pr['name']:12s} {len(pr['ids']):6d} tokens, tail at {pr['turn_at']}, {keep - 1} scored, "
              f"keep {keep}")
    print(f"gguf: {why}" + ("" if ok else "\n       convert the BF16 safetensors with llama.cpp's "
          "convert_hf_to_gguf.py (conversion/qwen4exp.py); this tool does not download or convert them"))
    print(f"dumper: {dump}" + ("" if dump_ok else f"\n       not found or not executable - build it: {DUMP_BUILD}"))
    if a.dry_run:
        print("dry run: nothing loaded, nothing written")
        return 0 if (ok and dump_ok) else 1
    if not ok:
        raise SystemExit(why)
    if not dump_ok:
        raise SystemExit(f"{dump}: not found or not executable; build it with: {DUMP_BUILD}")

    import numpy as np

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in list(out.glob("first.*")) + [out / "logpos.tsv", out / "meta.json", out / "logits.bin",
                                          out / "manifest.txt"]:
        f.unlink(missing_ok=True)
    meta = {"bf16_reference": True, "tool": "tools/qfn/gguf_ref.py", "model": os.path.abspath(a.gguf),
            "set": os.path.abspath(a.set), "dtype": "bf16", "topk": topk, "cap": a.cap or None,
            "dumper": str(dump), "partial": True, "prompts": []}

    def write_meta():   # crash-safe: meta.json exists from the start (marked partial) and always describes
        (out / "meta.json").write_text(json.dumps(meta, indent=1))   # only the prompts logpos.tsv+first.<k> hold
    write_meta()

    # the manifest: one prompt per line, "<keep> <id> <id> ..."; the dumper writes keep logits rows per prompt
    manifest = out / "manifest.txt"
    with manifest.open("w") as f:
        for pr, keep in zip(prompts, keeps):
            f.write(str(keep) + " " + " ".join(map(str, pr["ids"])) + "\n")
    logits = out / "logits.bin"
    threads = a.threads or (os.cpu_count() or 8)
    print(f"dumping with {dump} ({threads} threads) ...", flush=True)
    t0 = time.time()
    proc = subprocess.run([str(dump), os.path.abspath(a.gguf), str(manifest), str(logits), str(threads)],
                          capture_output=True, text=True)
    sys.stderr.write(proc.stderr)   # the dumper's human log (model load, per-prompt timing) goes to stderr
    if proc.returncode != 0:
        raise SystemExit(f"{dump}: exit {proc.returncode}; the reference directory holds no rows "
                         f"(meta.json says partial).  See the dumper's stderr above.")
    # the dumper's machine-readable stdout: one record per prompt, then a done record with the vocab and the row count
    recs = [json.loads(l) for l in proc.stdout.splitlines() if l.startswith("{")]
    done = [r for r in recs if r.get("done")]
    if not done:
        raise SystemExit(f"{dump}: no done record on stdout - the dump did not complete; stopping")
    done = done[0]
    vocab, rows = done["vocab"], done["rows"]
    total_rows = sum(keeps)
    # fail loudly on a short dump: the rows below would be keyed as the tail's but hold the wrong positions
    if rows != total_rows:
        raise SystemExit(f"{dump}: wrote {rows} rows, the manifest asked for {total_rows} - a silent truncation; "
                         f"the positions below would be wrong. Stop.")
    if not logits.is_file() or logits.stat().st_size != rows * vocab * 4:
        raise SystemExit(f"{dump}: {logits} is {logits.stat().st_size if logits.is_file() else 0} bytes, expected "
                         f"{rows * vocab * 4} ({rows} x {vocab} float32) - a short write. Stop.")
    load_s = round(time.time() - t0, 1)
    meta["load_s"] = load_s
    meta["vocab"] = vocab
    write_meta()

    data = np.fromfile(logits, dtype=np.float32)
    logf = open(out / "logpos.tsv", "w")
    nlines = 0
    row0 = 0   # the row offset of the current prompt in logits.bin
    for k, (pr, keep) in enumerate(zip(prompts, keeps)):
        ids = pr["ids"]
        n = len(ids)
        cap = keep - 1
        rows_k = data[row0 * vocab:(row0 + keep) * vocab].reshape(keep, vocab)
        row0 += keep
        first_line = nlines
        for t in range(cap):
            pos = n - keep + t   # positions n-1-cap .. n-2; the target is the prompt's own next token
            logf.write(logpos_row(pos, ids[pos + 1], rows_k[t], extra_id, topk) + "\n")
        nlines += cap
        (out / f"first.{k}").write_bytes(np.asarray(rows_k[-1], dtype=np.float32).tobytes())
        rec = next((r for r in recs if r.get("i") == k), None)
        dt = round((rec["prefill_s"] + rec["tail_s"]), 1) if rec else 0.0
        print(f"{pr['name']:12s} {n:6d} tokens, {cap} scored, {dt:7.1f} s", flush=True)
        meta["prompts"].append({"name": pr["name"], "first_line": first_line, "end_line": nlines,
                                "first": f"first.{k}", "s": dt})
        write_meta()   # after each prompt: a crash leaves meta.json describing exactly what was written
    logf.close()
    meta["total_s"] = round(time.time() - t0, 1)
    meta.pop("partial")
    write_meta()
    print(f"wrote {out}: {nlines} positions, {len(prompts)} first.<k> files, {meta['total_s']} s total")
    print(f"score engine runs with: kl.py compare {out} <run dir> ...")
    return 0


def main():
    ap = argparse.ArgumentParser(description="the BF16 model's next-token distributions on the KL prompt set via "
                                              "llama.cpp, stored as a kl.py reference directory (CPU; see the header)")
    ap.add_argument("--gguf", default=os.environ.get("QFN_BF16_GGUF"),
                    help="a BF16 GGUF of Qwen4-35B-A3B (converted from the BF16 safetensors with llama.cpp's "
                         "convert_hf_to_gguf.py); never downloaded or converted here - $QFN_BF16_GGUF if unset")
    ap.add_argument("--set", default=str(HERE / "kl-set-qwen4.json"),
                    help="the frozen prompt set (default: kl-set-qwen4.json beside this tool)")
    ap.add_argument("--out", required=True, help="the reference directory to write (a kl.py run directory)")
    ap.add_argument("--only", help="comma list of prompt names (a timing probe of some prompts)")
    ap.add_argument("--cap", type=int, default=0, help="score only the last N tail positions per prompt "
                                                        "(a timing probe; meta.json records it)")
    ap.add_argument("--dumper", help="the gguf_ref_dump binary (default $GGUF_REF_DUMP, else <repo>/scratch/"
                                     "gguf_ref_dump)")
    ap.add_argument("--threads", type=int, default=0, help="the dumper's threads (default: every core - but pass "
                                                            "your box's CPU quota: mangonel's is ~20, not the 40 "
                                                            "nproc reports, and oversubscribing thrashes; see the "
                                                            "header)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and the GGUF/dumper checks; touch nothing")
    a = ap.parse_args()
    if a.cap < 0:
        ap.error("--cap must be >= 0")
    return cmd_ref(a)


if __name__ == "__main__":
    raise SystemExit(main())