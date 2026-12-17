# REPORT-bf16-ref-llamacpp - a feasible CPU path for the Qwen4 BF16 KL reference: llama.cpp, built and CPU-verified

Plan: PLAN-bf16-ref-llamacpp.md. Base bf16-kl-harness (0177bf98a1). Branch saguaro/q1-bf16-ref-llamacpp.
No GPU was touched: no CUDA/HIP binary, no engine, no nvidia-smi. Everything below ran on CPU in this worktree
only; the model at /opt/llm/models and the GGUF output dir were not read, listed or written here (the task keeps
me inside the worktree), so the conversion, the real dump, the measurement and the real-model correctness checks
are the manager's - their exact commands are below.

## The route (the plan's question: is llama.cpp a feasible CPU path?)

Yes, and it is the first-choice route the plan asked for. Three things were verified on a current llama.cpp
checkout (cloned `--depth 1` of the repo's default branch into `scratch/`; the plan said "main" but the repo's
default branch is `master` - `main` does not exist - at 77d428c):

1. **The converter supports the architecture.** `convert_hf_to_gguf.py` dispatches through `conversion/`, and
   `conversion/qwen4exp.py` registers `Qwen4MoeForCausalLM`, `Qwen4MoeForConditionalGeneration`,
   `Qwen4ForCausalLM` and the Exp variants - exactly the check `tools/qwen4/models.json` names for the engine's
   own day-one conversion (its `llama_cpp.check`). `conversion/__init__.py` maps every Qwen4 arch to `qwen4exp`.
2. **The graph is finalized, not a stub.** `src/models/qwen4exp.cpp` (the `qwen4exp` arch, `LLM_ARCH_QWEN4EXP`)
   carries **no** "pending reimplementation / do not use as a reference" tag - the `ref/upstream-llama.cpp`
   272aad8b snapshot of the same file did (its line 9-10 `[TAG_QWEN4_REIMPLEMENT]`). The graph uses llama.cpp's
   own CPU kernels for this architecture's hard parts: `ggml_gated_delta_net_ext` for the gated delta rule (the
   op transformers falls back to pure PyTorch on, ref/probe.log) and the QSA indexer - the reason this route is
   fast where bf16_ref.py's transformers path was not.
3. **The converter writes every key the loader fetches strictly.** `Qwen4ExpTextModel` inherits
   `_LinearAttentionVReorderBase -> Qwen3NextModel -> Qwen2MoeModel`; the chain writes the `ssm.*` keys
   (`qwen.py:459-463`: conv_kernel, state_size, group_count, time_step_rank, inner_size), `qwen4exp.py` writes
   hyper-connection / indexer / compress-ratios / PLE, and the generic base writes context_length /
   embedding_length / block_count / expert keys - so a converted GGUF loads (the loader throws on a missing
   strict key; e.g. `qwen4exp.context_length`, which the tiny fixture below had to add by hand).

So plan step 3 (llama.cpp lacks qwen4_moe -> fall back to a vectorised CPU delta-rule in bf16_ref.py) is **not
triggered**: llama.cpp has the architecture, and building the alternative would be premature. The dumper below is
the plan's "small llama.cpp-based dumper" option, chosen over `llama-perplexity --kl-divergence-base` because
perplexity's KL output is not the `logpos.tsv` / `first.<k>` / `meta.json` reference directory kl.py compare
reads; the dumper emits exactly that directory (reusing bf16_ref.py's own row writer), so **kl.py needs no change
and no kl.py reader test is owed** (the plan's conditional test).

## What changed

One commit, two new files (step 1, 882b483b99):

1. **tools/qfn/gguf_ref_dump.cpp (new)** - a small out-of-tree dumper (CPU only, `n_gpu_layers = 0`). It reads a
   manifest of `<tail> <id> <id> ...` prompts (one per line) and, per prompt, prefills the head
   (`ids[0 .. n-tail-1]`) in 512-token chunks for its KV only (no logits), then decodes the last `tail` positions
   one at a time reading `llama_get_logits_ith` after every one, clearing the KV **and the recurrent state**
   between prompts (`llama_memory_clear`) so each prompt is scored independently. It writes the raw float32
   per-position logits, validates every token id against the model's vocab, and fails loudly (non-zero, a reason)
   on a decode error, a short write, a tail out of range, or a malformed manifest (non-integer token, no prompts)
   - never a silent misparse. stdout is machine-readable JSON lines (one `{i,n,tail,prefill_s,tail_s}` per prompt,
   then a `{done,vocab,prompts,rows,bytes}` record); the human log goes to stderr. Built against a llama.cpp
   build with the same one-line g++ command `tools/llm_logits_dump.cpp`'s header documents.

2. **tools/qfn/gguf_ref.py (new)** - the writer. It checks the GGUF (exists, non-empty, `GGUF` magic) and the
   dumper binary, writes the manifest (`tail = keep = cap+1` per prompt), runs the dumper once for all prompts,
   validates the dump's row count and byte size against the plan (a short dump fails loudly, the bf16_ref L1
   lesson), and formats the logits into a kl.py reference directory with **bf16_ref.py's own `logpos_row`** - the
   same `logpos.tsv` / `first.<k>` / `meta.json` shapes and the same crash-safe meta protocol (partial first,
   re-written per prompt, finalized at the end), `meta.json` carrying `bf16_reference: true`. The scored positions
   are the set's tail (`n-1-cap .. n-2`, target `ids[p+1]`, starting exactly at `turn_at`), matching bf16_ref.py
   and the engine's split, so a run's rows line up by position key. Mirrors bf16_ref.py's CLI: `--only`, `--cap`,
   `--dry-run`, `--threads`.

The reference directory kl.py compare consumes is unchanged in shape from bf16_ref.py's, so the scoring side
(`kl.py compare <ref> <run> ...`, the BF16 closeness ranking) is identical. The dumper's raw `logits.bin`
(~6 GB for the full set) is kept in the output dir for re-formatting without re-dumping; kl.py ignores it, so it
can be deleted after a successful compare if the disk is tight.

## Exact commands for the full run (the manager's - they need the model and the cards' box)

Run from the worktree root on mangonel. `scratch/` is gitignored, so a fresh checkout re-does steps 1-2; this
worktree already has `scratch/llama.cpp` (master 77d428c) and `scratch/build-llama` from the CPU verification.

```sh
# 1. llama.cpp, CPU only (the plan's -DGGML_CUDA=OFF; -DLLAMA_CURL=OFF keeps the build self-contained)
git clone --depth 1 --single-branch --branch master https://github.com/ggml-org/llama.cpp scratch/llama.cpp
cmake -S scratch/llama.cpp -B scratch/build-llama -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=OFF -DLLAMA_CURL=OFF
cmake --build scratch/build-llama -j 20          # -j at the CPU quota, not nproc (see THREADS below)

# 2. the dumper, against that build (the libllama/libggml .so's live in scratch/build-llama/bin)
g++ -O2 -std=c++17 -I scratch/llama.cpp/include -I scratch/llama.cpp/ggml/include \
    tools/qfn/gguf_ref_dump.cpp -o scratch/gguf_ref_dump \
    scratch/build-llama/bin/libllama.so scratch/build-llama/bin/libggml.so \
    scratch/build-llama/bin/libggml-base.so scratch/build-llama/bin/libggml-cpu.so \
    -lm -pthread -Wl,-rpath,"$PWD/scratch/build-llama/bin"

# 3. convert the BF16 safetensors to a BF16 GGUF (a python with the converter's requirements; ~106 GB out)
python3 -m pip install -r scratch/llama.cpp/requirements/requirements-convert_hf_to_gguf.txt
python3 scratch/llama.cpp/convert_hf_to_gguf.py /opt/llm/models/Qwen4-35B-A3B-BF16 --outtype bf16 \
    --outfile /opt/llm/models/Qwen4-35B-A3B-BF16-gguf/Qwen4-35B-A3B-BF16.gguf

# 4. timing probe - ONE prompt, cheap (--cap 100), watch wall time and peak RSS
/usr/bin/time -v python3 tools/qfn/gguf_ref.py \
    --gguf /opt/llm/models/Qwen4-35B-A3B-BF16-gguf/Qwen4-35B-A3B-BF16.gguf \
    --out scratch/refprobe --only yaml-config --cap 100 --threads 20

# 5. the full reference (all 6 prompts; meta.json's total_s is the measured total)
python3 tools/qfn/gguf_ref.py \
    --gguf /opt/llm/models/Qwen4-35B-A3B-BF16-gguf/Qwen4-35B-A3B-BF16.gguf \
    --out /data/llm/bench/kl-ref-bf16 --threads 20

# 6. score an engine arm against it (the engine runs are the GPU half - the manager's)
python3 tools/qfn/kl.py run --config CFG.json --set tools/qfn/kl-set-qwen4.json --out RUN_DIR
python3 tools/qfn/kl.py compare /data/llm/bench/kl-ref-bf16 RUN_A RUN_B [...]
```

**THREADS - read this before running.** `--threads` defaults to `os.cpu_count()`, which OVERCOUNTS on a quota'd
box: mangonel reports 40 (`nproc`) but its cgroup CPU quota is ~20 cores (ref/probe.log's transformers run got
2030% CPU with `--threads 40`). Oversubscribing the quota thrashes catastrophically - measured on the tiny
synthetic below: <=20 threads 0.3-0.5 s, 32 threads 41 s, 40 threads times out. Pass `--threads` at or below the
box's current quota (read `cpu.max`; ~20 on mangonel). The header and `--help` of gguf_ref.py say so.

## Measured time / RAM

**Measured here (CPU, tiny synthetic qwen4exp GGUF - mechanics only, NOT representative of the real model):** the
dumper runs the 2-prompt synthetic set (104 tokens, vocab 512, 8 layers, 25 MB) in ~0.3 s at <=20 threads; the
thread cliff above is the only real-model-independent number. The real model (106 GB, 40 layers, vocab ~248,320)
cannot be run here - its checkpoint is outside the worktree - so the full-set time and RAM are unmeasured.

**What the run reports (no extrapolation needed for the full set):** the dumper prints `prefill_s` and `tail_s`
per prompt and gguf_ref.py copies them into `meta.json`, with `total_s` for the whole run. The full set is
100,286 tokens: ~94,102 head tokens prefilled in batched 512-chunks (compute-bound, the efficient path) plus
6,184 single-token tail decodes (bandwidth-bound: each reads the ~6 GB of active BF16 expert weights). For a quick
estimate before committing to the full run, probe one prompt (step 4) and scale - but prefill and tail have
different per-token costs, so scaling prefill_s and tail_s separately (both in the probe's meta.json) is the
honest extrapolation. The plan's premise is that this route is far faster than the transformers fallback, which
did not finish 9,485 tokens in 60 min (ref/probe.log); llama.cpp's fused CPU kernels are exactly what that path
lacked, and the probe settles the real rate.

**RAM / disk (estimates, unmeasured on the real model):** the dumper loads the GGUF with llama.cpp's default mmap
(`use_mmap = true`), so the ~106 GB is mapped, not read into anonymous RAM - RSS grows toward the touched weight
pages but stays file-backed and reclaimable. mangonel had ~91 GB free + ~66 GB reclaimable cache at probe time;
the MoE's semi-random expert access (8 of 256 experts per token) can pull most of the 106 GB into page cache over
a full pass, so under pressure some of it is evicted and re-read from NVMe - watch RSS and swap on the first run.
The writer's `logits.bin` (~6.1 GB: 6,184 rows x 248,320 x float32) is loaded only after the dumper exits (no
overlap). Disk: the GGUF is ~106 GB (NVMe had ~249 GB free per the plan - confirm before converting); the
reference directory itself is ~13 MB (6,178 logpos lines + 6 first.<k> at ~1 MB each), as in the sibling report,
plus the deletable ~6 GB logits.bin.

## Correctness checks

**Verified here (CPU, synthetic - proves the mechanics and the format, not the real-model numerics):**

- `scratch/smoke_dumper.py` (gitignored), five contracts on the tiny synthetic qwen4exp GGUF, all pass:
  1. **determinism** - two identical runs are bit-identical;
  2. **position alignment** - tail-32 vs tail-8 on one prompt agree on the shared last 8 positions (min cosine
     0.99998, top-1 8/8): a position shift would give unrelated rows, float-order noise gives near-identical ones;
  3. **causality** - the prompt truncated after position 40 gives the same row at 40 as the full run (cosine
     0.999997): the tail decode sees exactly `ids[0..p]` and nothing after;
  4. **inter-prompt state reset** - prompt 2 alone == prompt 2 after prompt 1 in one run (cosine 1.0, top-1 20/20):
     `llama_memory_clear` resets the KV and the recurrent state;
  5. **multi-chunk prefill** (the load-bearing one - the real model prefills ~28K tokens in 512-chunks) - a
     two-chunk prefill + one decode at position 1000 equals 1000 sequential decodes (cosine 0.999996): chunked
     prefill carries the gated-delta-rule state correctly across chunks.
- Malformed manifests fail loudly (rc 1, a reason): non-integer token, `tail > n`, empty manifest.
- `gguf_ref.py` end-to-end + kl.py read-back: the written directory is read by **kl.py's own `read_run`/`compare`**
  - positions `turn_at..n-2`, 64 topk columns, `first.<k>` = vocab x float32; `compare ref ref` gives KL 0 /
  top-1 100% / first 2/2, and `compare ref1 ref2` (a second random-weight seed, so genuinely different logits)
  gives KL 0.0076 with the BF16 closeness ranking - i.e. the format is exactly what kl.py consumes and the
  scoring path works on it.

**Owed to the manager (need the real model; the engine check also needs the cards - none run here):** the plan's
step-2 correctness bar:

1. **vs the engine's UD-Q4_K_XL reference** - run the engine arm on the probe prompt (`kl.py run`), dump the BF16
   reference on the same prompt (`gguf_ref.py --only <probe> --cap 100`), then `kl.py compare`: the BF16 GGUF's
   top-1 on the probe's first 100 positions should agree with the engine's at a sane rate (high, not 100% - the
   quant's rounding shows as a few flips; a wrong graph would be far lower).
2. **vs transformers, a handful of positions** - run bf16_ref.py (the slow path) on 16-32 tokens only and compare
   its logits to the llama.cpp dump's at the same positions (`kl.py compare <transformers-ref> <llamacpp-ref>`
   should be near-zero KL): this bounds how far the llama.cpp qwen4exp graph + chunked-prefill numerics drift from
   the trusted (slow) transformers path, and is the check that the *reference itself* is correct - the synthetic
   above cannot show that (no real weights, no oracle).
3. **confirm the real converted GGUF loads** on master's qwen4exp (the PLE dims of the real config satisfy the
   graph's `ple_head_dim * n_heads == n_embd` by construction - unlike the repo's tiny fixture, see open question
   1 - but a first load is the confirmation).

## Tests run and their results

The plan names no test module, so no repo test module was run (per the task: only plan-named modules, one at a
time). CPU checks, all in this worktree:

- `python3 -m py_compile tools/qfn/gguf_ref.py tools/qfn/bf16_ref.py tools/qfn/kl.py tools/qwen4_dayone.py` - clean.
- `g++ -O2 -std=c++17 -Wall -Wextra -fsyntax-only tools/qfn/gguf_ref_dump.cpp` (against the clone's headers) - clean,
  no warnings; the full build + link (the command above) - rc 0.
- `scratch/smoke_dumper.py` - the five contracts above, all OK (cosines >= 0.99998).
- malformed-manifest checks - all rc 1 with the reason.
- `gguf_ref.py --dry-run` - prints the plan (6 prompts, the GGUF + dumper checks) and touches nothing; the real
  synthetic run + `kl.py compare` read-back above - OK.
- The llama.cpp CPU build itself (`-DGGML_CUDA=OFF -DLLAMA_CURL=OFF`, all targets) - rc 0.

## GPU / manager owed (none run here)

1. The conversion (step 3) and the real dump (steps 4-5) - they need /opt/llm/models, outside this worktree.
2. The real-model timing/RAM measurement + extrapolation (step 4's probe, then the full run's meta.json).
3. The engine arms: `kl.py run` per kernel/quant under comparison (GPUs), then `kl.py compare <bf16-ref> <runs>`.
4. The two real-model correctness checks above (top-1 vs the engine's UD-Q4_K_XL reference; a handful of positions
   vs transformers on 16-32 tokens) and the first-load confirmation of the real GGUF.
5. On the first real compare, the sibling report's `first.<k>` alignment note still applies (the reference writes
   position n-1's logits; if an engine run's first.N is a different row, only the first-KL column mismatches).

## Open questions

1. **The repo's tiny synthetic fixture does not load on master's qwen4exp.** `tools/qwen4/make_synthetic.py
   --tiny` writes `ple_dim = 32`, but master's `build_ple` needs `ple_head_dim * n_heads == n_embd` (the PLE
   embedding's width must equal n_embd for the ple_key/ple_value mul_mats): 32 x 16 = 512 != 256, so the graph
   aborts on `ggml_can_mul_mat`; its IQ4_NL PLE table also does not divide a 16-wide row (block 32). My CPU
   verification therefore used a corrected fixture (ple_dim 16, an F32 PLE table, plus the `context_length` key
   the generic loader fetches strictly), generated in scratch/ by monkeypatching make_synthetic - not committed.
   The real model's PLE dims come from its own config and satisfy the constraint by construction (the converter
   and the graph ship together), but if `tools/qwen4/crosscheck.py` relies on `--tiny` loading through llama.cpp,
   it is stale on master and someone should reconcile the fixture.
2. **Which llama.cpp the reference comes from.** I used current master (77d428c), per the plan's "current
   llama.cpp"; its qwen4exp graph is finalized (no reimplementation tag). The repo's engine pins PR 33626
   (c1ba741d) for its own conversion. If the manager wants the BF16 reference and the engine to come from the same
   llama.cpp (to rule out cross-version graph drift out of the KL), check out c1ba741d and rebuild - the dumper is
   version-agnostic (standard llama.cpp C API: `llama_process`, `llama_get_logits_ith`, `llama_memory_clear`).
3. **master's qwen4exp numerics vs the true Qwen4 model are unverified here.** The synthetic proves the dumper's
   mechanics and the format; only the manager's transformers-vs-llamacpp check (a handful of positions) can show
   the graph + chunked-prefill numerics match the trusted path on real weights. Until then the reference's own
   accuracy is assumed, not measured.
4. **The reference's numerics set the noise floor.** The llama.cpp dump (BF16 GGUF, chunked prefill + single-token
   tail), the engine's UD-Q4_K_XL run (batched head + verify windows) and transformers (sequential, BF16) sum in
   different orders - which is what the harness measures, but it means the runtime-induced gap (bounded by open
   question 3's check) is part of every KL the comparison reports, alongside the quantization error.
5. **RAM under a 106 GB mmap on mangonel.** Unmeasured; the MoE's semi-random expert access may thrash the page
   cache (NVMe re-reads) if the free RAM is lower than at probe time. The manager watches RSS/swap on the first run.
6. **The converter's environment.** It needs torch + transformers + numpy + safetensors + sentencepiece
   (`requirements-convert_hf_to_gguf.txt`; gguf-py is auto-found from the checkout). Neither this worktree's
   system python3 nor /opt/llm/saguaro/.venv has torch - the manager uses a python that does (e.g. the bf16ref venv
   that ran the probe, or pip install -r). And the BF16 source dir must carry the tokenizer files the converter
   reads for vocab/chat template (probe.log counted only config.json + 33 safetensors; confirm the tokenizer is
   there or point the converter at a dir that has it).