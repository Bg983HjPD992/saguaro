# REVIEW-RESULT.md - bf16-ref-llamacpp review

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff 0177bf98a1401017ea32b538cb6114749eab36bf..HEAD` read-only against PLAN-bf16-ref-llamacpp.md and
REPORT-bf16-ref-llamacpp.md. The range is two commits (882b483b99 step 1: tools/qfn/gguf_ref_dump.cpp +
tools/qfn/gguf_ref.py; 7fbf6c3b4c: the REPORT), 3 files, +701/-0, every file new (name-status: 3 x A). No
correctness bug found. Feature-OFF is byte-identical by construction: no existing file is touched, nothing imports
gguf_ref (grep over tools/ serve/ src/ engines/ finds no reference outside the two new files), kl.py and bf16_ref.py
are untouched, serve/qfn_engine.py + serve/env_switches.py are 0-line diffs (the generated-file rule is vacuous -
no generated file changed, so none needed its source + generator). No locks are added anywhere; the dumper is
single-threaded at the API level (ggml's internal parallelism only), its machine-readable JSON lines go to stdout
with an fflush per record and its human log to stderr (gguf_ref_dump.cpp:120-124), and the writer captures both
pipes and echoes the dumper's stderr only after it exits (gguf_ref.py:136-141) - no stdout/stderr interleaving
path exists. No test changed from answered to refused/fails, no assertion weakened (every file is new; the plan
names no test module; its one conditional test - "if kl.py cannot read it, add the reader to kl.py with a test" -
is not triggered, see conformance 1e). No paths outside the repo in code (the /opt/llm and /data/llm strings in the
diff are all in the REPORT's manager-run commands, and the plan itself names the GGUF destination), no secrets, no
attribution trailers (git log trailer scan empty), git diff --check clean.

## Findings

### NITs (no code change owed to merge; each is a one-line hardening if a fix pass ever runs)

- **N1 - negative `--threads` silently means the oversubscribed default.** gguf_ref.py:133 takes
  `threads = a.threads or (os.cpu_count() or 8)`, so `--threads -5` is truthy and is passed through; the dumper's
  `threads > 0 ? threads : hardware_concurrency()` (gguf_ref_dump.cpp:198) then silently falls back to every
  hardware core - exactly the quota-thrashing default the file's own THREADS header warns about
  (gguf_ref.py:42-45, verified real on this box: scratch/synth/lt20.time elapsed=0.45 s vs lt32.time
  elapsed=41.02 s). `--cap < 0` is rejected with ap.error (gguf_ref.py:213-214, the sibling's N1 fix); `--threads`
  deserves the same rejection (`a.threads < 0` -> ap.error) instead of a silent fallback.
- **N2 - manifest token ids are cast to int32 without a range check.** gguf_ref_dump.cpp:162-164 parses each id as
  `long long` and casts to `llama_token` (int32); a hand-written manifest id above INT32_MAX wraps (e.g. 2^32+8 ->
  8) and then passes the vocab range check (gguf_ref_dump.cpp:223) as a different, valid token - a silently wrong
  reference from a malformed manifest, the failure class the file's header says it never has ("never a silent
  misparse", gguf_ref_dump.cpp:17-18). gguf_ref.py only ever writes the frozen set's ids (small), so the risk is
  hand-edited manifests only; rejecting `v > INT32_MAX` at parse time (next to the tail range check,
  gguf_ref_dump.cpp:167-171) closes it.
- **N3 - the committed header under-documents one stdout field.** gguf_ref_dump.cpp:15 documents the per-prompt
  record as `{"i","n","tail","prefill_s","tail_s"}` but the printf at gguf_ref_dump.cpp:120-121 also emits
  `tail_tok_s`; REPORT:51 repeats the shorter shape. The field is additive and the writer ignores unknown keys
  (gguf_ref.py:143-148 picks by `i`/`done`), so this is cosmetic - align the comment (and the report line) with
  the printf.

### INFOs

- **O1 - the four manager-run items and the conformance rule (see the conformance section).** The conversion
  (1c), the real dump (1d's run half), the real-model measurement (2a) and the two real-model correctness checks
  (2b/2c) are not committed by the coder. I classify them as manager-run items delegated by the plan itself
  ("then document the run (the manager runs it)", PLAN:8) and blocked by the coder's sandbox (the checkpoint is at
  /opt/llm/models - outside the worktree, which the task rules forbid reading/writing; the engine check needs the
  cards), listed with exact commands in the REPORT (steps 3-5 + "Owed to the manager" 1-3 + the GPU list) - the
  same structure the sibling bf16-kl-harness branch had and was merged under (its FIX-REPORT, the base commit
  0177bf98a1, re-lists "the mangonel probe/full set, the engine arms' run+compare, the first.N alignment
  confirmation" as GPU owed to the manager through the fix cycle; the branch merged at 2d181da86d). Nothing
  in-repo is missing: the tools and the report are complete, and the GGUF (106 GB, /opt/llm/models) and the
  reference directory (wherever the manager puts it) are data outside the repo by design - kl.py consumes them by
  path, not by repo membership. If the manager reads the brief's "required item missing or deferred -> FIX-FIRST"
  rule more strictly over 1c/2, note that no further coder round inside this sandbox can close those items (the
  model is outside the worktree, the engine needs the cards): the resolution is a manager act - run the REPORT's
  steps 3-5 and the two correctness checks - not another coder or reviewer round.
- **O2 - the verification lives in gitignored scratch; re-verified here.** The five smoke contracts
  (scratch/smoke_dumper.py) and the two synthetic reference directories (scratch/ref1, ref2) are uncommitted by
  design (scratch/ gitignored, the house pattern for tool verification - the rdna-mall review's NIT precedent), so
  a fresh checkout cannot re-run them; the plan owes no committed test (the conditional at 1e is not triggered).
  I re-verified the load-bearing claims first-hand: a1.bin == a2.bin bit-identical (the determinism contract);
  the kl.py read-back reproduces the REPORT's numbers exactly - `kl.py compare scratch/ref1 scratch/ref1
  scratch/ref2` gives self-compare KL 0.000000 / top-1 100% / first 2/2 and the cross-seed compare KL 0.007638
  with the BF16 closeness ranking (REPORT's "KL 0.0076"); the thread-cliff files (lt20 0.45 s vs lt32 41.02 s)
  match the REPORT's "<=20 threads 0.3-0.5 s, 32 threads 41 s"; the set figures re-derived from
  tools/qfn/kl-set-qwen4.json match every number in the REPORT (6 prompts, 100,286 tokens, 6,178 scored positions,
  keeps sum 6,184, head tokens 94,102, longest 29,054; the scored positions start at n-1-cap = turn_at - checked
  on prose-ops: 21054-1-1030 = 20023 = the set's turn_at - so the reference's rows line up by position key with
  engine runs, which is what kl.py compare intersects on, kl.py:405-409).
- **O3 - the report's open question 1 (the `--tiny` fixture) is verified plausible and ships nothing broken.**
  tools/qwen4/make_synthetic.py:45 sets tiny ple_dim=32; master's graph takes ple_head_dim = n_embd_per_layer
  (scratch/llama.cpp/src/models/qwen4exp.cpp:128), reshapes the PLE embedding to ple_head_dim * n_heads
  (:1739) and mul_mats it against ple_key {n_embd, hc_dim} (:297): 32 * 16 = 512 != 256 for the tiny dims, so the
  graph aborts on the shape - as the REPORT says. No committed test loads `--tiny` through llama.cpp
  (tools/qwen4/test_qwen4_tools.py:34 reads the tiny file back through the repo's own GGUF reader), so the
  staleness is a disclosed pre-existing follow-up (crosscheck.py's referee usage), not a defect of this diff.
- **O4 - the REPORT's step-5 `--out /data/llm/bench/kl-ref-bf16` is the manager's on-box choice.** The plan's
  one-writable-path-outside clause bound the coder, not the manager; the code takes `--out` as an argument
  (gguf_ref.py:201) and the sibling used a generic path (REPORT-bf16-kl-harness.md:50). The manager should just
  keep the disk note in mind (the REPORT's own figures: ~13 MB of reference plus the deletable ~6 GB logits.bin).

## Verification performed (CPU-only, in this worktree; no GPU, no engine, no nvidia-smi; the plan names no test
## module, so none was run - these are re-checks of the delivered tools and the REPORT's claims)

- **The dumper's llama.cpp API usage matches the pinned checkout's contracts.** scratch/llama.cpp is the clone the
  REPORT names (master 77d428c; .git/HEAD = master - the plan's "main" indeed does not exist, the deviation is
  disclosed). llama.h:1040-1056 (batch_ext_init/free/clear, add_token returns the batch index or -1/-2/-3),
  :1102-1117 (set_output_logits, set_pos), :1119-1123 (llama_process "return values are the same as
  llama_decode()"), :1166 (get_logits_ith), :791-794 (memory_clear's `data`) - every call site in
  gguf_ref_dump.cpp checks the documented error codes (gguf_ref_dump.cpp:66-72, 76-81, 91-97, 100-105) and frees
  the batch on every exit path (no leak, no double free: the error paths free and return, the success path frees
  once at :118).
- **The inter-prompt reset claim holds.** `llama_memory_clear(mem, true)` (gguf_ref_dump.cpp:232) dispatches to
  llama_memory_hybrid::clear (scratch/llama.cpp/src/llama-memory-hybrid.cpp:141-144), which clears both the
  attention and the recurrent memory, and llama_memory_recurrent::clear(data=true) zeroes the state buffers
  (scratch/llama.cpp/src/llama-memory-recurrent.cpp:179-200) - qwen4exp is a hybrid arch, so KV and the
  gated-delta-rule state both reset; smoke contract 4 (scratch/smoke_dumper.py:94-105) corroborates empirically.
- **The route's verification claims hold.** conversion/qwen4exp.py:29-30 registers Qwen4MoeForCausalLM /
  Qwen4MoeForConditionalGeneration / the Qwen4 variants; conversion/__init__.py:318-323, 476-478 maps every Qwen4
  arch to qwen4exp - exactly the check tools/qwen4/models.json's llama_cpp block names ("conversion/qwen4exp.py
  registers Qwen4MoeForCausalLM and Qwen4ForCausalLM"); the ssm.* keys are written at
  scratch/llama.cpp/conversion/qwen.py:459-463 (the REPORT's cite is exact). The graph is finalized: master's
  src/models/qwen4exp.cpp carries no reimplementation tag, while the repo's 272aad8b snapshot does
  (ref/upstream-llama.cpp/qwen4exp.cpp:9-10, "[TAG_QWEN4_REIMPLEMENT] ... do not use it as a reference").
- **The teacher-forcing and position math are right.** The dumper prefills the head in explicit-position 512-chunks
  for KV only and decodes the last `tail` tokens one at a time at explicit positions, reading
  llama_get_logits_ith after every one (gguf_ref_dump.cpp:57-117), so row t of a prompt is the distribution after
  ids[0..n-tail+t] predicting ids[n-tail+t+1]; the writer keys position n-keep+t with target ids[pos+1]
  (gguf_ref.py:173-175) - the identical convention to bf16_ref.py:161-163 - and first.<k> is the position n-1 row
  (gguf_ref.py:177 = bf16_ref.py:165), the SAGUARO_DUMP_FIRST_LOGITS meaning kl.py's first_kl consumes
  (kl.py:385-393). Chunked-prefill equivalence across the gated-delta state is smoke contract 5
  (scratch/smoke_dumper.py:107-121, the load-bearing one for the real model's ~94K head tokens).
- **The format is exactly what kl.py reads.** read_run slices logpos.tsv by meta's first_line/end_line and reads
  columns 0, 1, 2 and 8..8+TOPK (kl.py:369-382); logpos_row writes exactly those (bf16_ref.py:93-95, reused
  unchanged via the import at gguf_ref.py:52); meta's prompts carry name/first_line/end_line/first with no error
  key, and bf16_reference: true routes compare's closeness ranking (kl.py:491, 520-534); the crash-safe meta
  protocol (partial first, re-written per prompt, finalized, gguf_ref.py:119-125, 183, 186-187) is the sibling's
  L2 fix carried over, and the row-count/byte-size validation against the plan (gguf_ref.py:149-156) is the L1
  lesson carried over. `--cap < 0` rejected (gguf_ref.py:213-214, the N1 fix carried over). Read-back reproduced
  end-to-end here (O2).
- **The committed source builds clean and the tool behaves.** `g++ -O2 -std=c++17 -Wall -Wextra -fsyntax-only`
  of tools/qfn/gguf_ref_dump.cpp against scratch/llama.cpp's headers: rc 0, no warnings (re-run here). The built
  scratch/gguf_ref_dump answers usage with rc 2 (re-run here). `gguf_ref.py --dry-run` (re-run here against a
  4-byte fake GGUF in scratch plus the built dumper): prints the six-prompt plan with the set's real figures and
  touches nothing - the dry-run return precedes the mkdir/writes (gguf_ref.py:104-115).

## Plan conformance (every numbered item the PLAN requires; the plan names no PLAN-UPDATE or RCA)

- **Step 1, llama.cpp route (the plan's first choice):**
  - 1a. current llama.cpp checkout in the worktree's scratch, CPU build -DGGML_CUDA=OFF: **done in-worktree**
    (scratch/llama.cpp @ master 77d428c + scratch/build-llama, logs in scratch/; the exact commands are
    REPORT:76-78). Not committable by design - the plan places the checkout in scratch/, which .gitignore:22
    keeps out; the "main" -> "master" deviation is disclosed (REPORT:11-13) and verified (.git/HEAD).
  - 1b. check convert_hf_to_gguf.py supports qwen4_moe: **done** - verified above (converter registration +
    arch mapping + the finalized graph + the models.json check's exact wording); REPORT's route section items 1-3.
  - 1c. convert to a BF16 GGUF into /opt/llm/models/Qwen4-35B-A3B-BF16-gguf/: **not done - manager-run** (O1).
    The checkpoint is outside the worktree and the task rules forbid reading/writing outside it (the plan's
    one-writable-path clause conflicts with the task rules; the coder followed the task rules and disclosed -
    REPORT:4-7, 194). Command: REPORT:88-90.
  - 1d. teacher-forced logits for kl-set-qwen4.json's prompts in the format kl.py reads: the tooling half is
    **done (commit 882b483b99)** - the plan's "small llama.cpp-based dumper" option, chosen over
    llama-perplexity --kl-divergence-base for a stated reason (perplexity's output is not the reference directory
    kl.py compare reads, REPORT:34-37); the format is verified byte-compatible with kl.py's own reader (above);
    the real dump is **manager-run** (O1), commands REPORT:93-100.
  - 1e. "if kl.py cannot read it, add the reader to kl.py with a test": **not triggered** - kl.py reads the
    directory unchanged (kl.py:0-line diff; verified against read_run/compare above), so no reader and no test is
    owed. The REPORT's claim at REPORT:35-37 holds.
- **Step 2, measure + verify correctness:**
  - 2a. measure ONE prompt (timing + RAM), extrapolate the full set: **manager-run** (O1) - blocked by 1c; the
    probe command is REPORT:92-95 and the honest extrapolation method (scale prefill_s and tail_s separately, both
    in the run's meta.json) is REPORT:120-128. The model-independent mechanics are measured here (the thread
    cliff, O2) and the REPORT marks the real-model figures unmeasured rather than guessing.
  - 2b. top-1 vs the engine's UD-Q4_K_XL reference on the probe prompt's first 100 positions: **manager-run**
    (O1) - needs the engine (the cards) and the 1d dump; the procedure is REPORT:165-168 + GPU-list item 3, with
    the expected sane-rate outcome stated.
  - 2c. a handful of positions vs transformers (16-32 tokens): **manager-run** (O1) - needs the model; the
    procedure and its meaning (bounds the llama.cpp graph + chunked-prefill drift from the trusted slow path) are
    REPORT:169-173.
- **Step 3, fallback if llama.cpp lacks qwen4_moe:** **not triggered, correctly** - the architecture exists (1b),
  and the REPORT says so before building anything big (REPORT:32-37); the vectorised-CPU-delta-rule alternative is
  properly not built.
- **REPORT-bf16-ref-llamacpp.md's four required contents:** **done** - the route (REPORT §The route), the exact
  commands for the full run (§Exact commands, including the THREADS quota caveat measured on this box), measured
  time/RAM (§Measured time/RAM - synthetic measured, real-model honestly marked unmeasured with the reason and
  the run's own reporting as the answer), correctness checks (§Correctness checks - five CPU contracts + the
  kl.py read-back verified here; the real-model checks listed as owed). The six open questions are accurate - I
  re-verified 1 (O3), 2 (the engine pins PR 33626 c1ba741d, models.json; the dumper uses only stable C API),
  and 6 (the converter's requirements) against the tree.

Conformance summary: every item that produces an in-repo artifact is done and committed (882b483b99, 7fbf6c3b4c);
the four items that produce no in-repo artifact are the plan's own manager-run items (PLAN:8 "the manager runs
it"), blocked by the sandbox (model outside the worktree, engine on the cards), listed with exact commands -
manager-owed, not coder-deferred (O1). No required item was skipped that the coder could have done; no test was
weakened; nothing went from answered to refused.

Rules checked: none touched - the diff adds two standalone analysis tools and a report; no engine, serve, config,
build or docs behaviour is touched, so no SPEC rule id applies. (The brief's plans/arch-next/SPEC-saguaro.md and
tools/review_lint.py are absent from this worktree - verified by find + git ls-files - so no rule ids could be
cited and no lint could be run here; the sibling branches' reviews note the same absence.)

REVIEW-RESULT.md the only file written and committed (force-added past the shared info/exclude that names it, the
house way); no code edited; no GPU, no engine, no nvidia-smi; nothing outside the worktree read, listed or
written; relative paths only; no cd, no git stash, no git add -A; no sub-agents; no questions asked; no
attribution lines.