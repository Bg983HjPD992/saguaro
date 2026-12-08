# C1 structured-output benchmark (one request at a time, greedy)

Seven kinds, two prompt sizes (about 1K and 8K tokens): `toolcall` (tool call with a JSON schema), `extract` (document to schema JSON), `array` (a 200-record JSON array, cut at max_new), `table` (copy a numeric table to JSON), `count` (1..600), `csv` (computed columns: n, n*n, n*n*n, fib mod 997 - the hard case), `free` (free-text control).

Ported from Strata's `tools/bench/c1json` (de8d8c508, the C1 structured-output drafting commit): the driver, the prompt generator, the summarizer and the prompts are upstream's byte for byte; this README is adapted to this tree. The draft sources they measure are `SAGUARO_SUFFIX_CONS` / `SAGUARO_SUFFIX_DIGIT0` (engines/qfn's SuffixDrafter, the port's step 1).

- `prompts/` : the generated prompts (committed), `manifest.json` lists sizes. Regenerate: `python mk_prompts.py OUT --tokenizer tokenizer.json` (seeded; sized with the Qwen4 `tokenizer-compat/tokenizer.json`).
- `c1json_run.py` : drives an engine over its line protocol (`<engine> --serve ...`), per run: decode tok/s and the identity of the greedy ids against a plain run (`--ref plain.json`). Upstream's engine prints a `SPEC ...` line per request (tokens per verify, forced tokens per verify, mean window width, verify ms) that the driver records when present; saguaro-qfn prints none - its draft counts ride the DONE line's tail fields - so those columns stay empty here and the graded ones are decode tok/s and the identity.
- `summarize.py` : side-by-side table of result files.
- The GPU-less replay of the draft sources over recorded outputs (upstream's `dump_sim.py` + `q4_draft_sim.cpp`, which model q4lite's own LookupCfg and verify-cost curve) is not part of this port; this tree's drafter-level replay is `suffix_drafter_test --simulate` (engines/qfn), which runs the ported SuffixDrafter over a recorded text.

Example (saguaro-qfn, Qwen4-35B-A3B, MTP + the C1 draft sources: the plain arm first, then the sources' arm measured against it):

    python c1json_run.py --prompts prompts --tokenizer tokenizer.json --template chat_template.jinja --label qfn_plain --out qfn_plain.json \
      -- saguaro-qfn --serve --pack <pack> --ple-gguf <pack>/ple.gguf --max-context 16384 --mtp <pack>/mtp --spec 3
    python c1json_run.py --prompts prompts --tokenizer tokenizer.json --template chat_template.jinja --label qfn_c1 --out qfn_c1.json --ref qfn_plain.json \
      --env SAGUARO_SUFFIX_CONS=12 --env SAGUARO_SUFFIX_DIGIT0=15 \
      -- saguaro-qfn --serve --pack <pack> --ple-gguf <pack>/ple.gguf --max-context 16384 --mtp <pack>/mtp --spec 3

`SAGUARO_SUFFIX_DIGIT0` is the pack tokenizer's '0' token id (15 in the Qwen4 tokenizer the prompts are sized with; check it against the pack). The suffix drafter runs by default (`--suffix-draft 3`), so the two env variables are the only difference between the arms. Both arms must produce identical ids (the verify window decides every emitted token); the C1 arm's decode tok/s on `count`/`csv` (the numeric drafter) and `toolcall`/`extract`/`table` (the consensus lookup) is the measurement, and `free` is the control that should not move.