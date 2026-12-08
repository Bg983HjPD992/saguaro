# FIX-REPORT - i4-mmq-direct-verify: REVIEW-RESULT findings fixed

Six named-path commits on top of `cdb93d8ec`, one per fix site (no attribution lines, no `git add -A`):

| Commit | What it fixes | Files |
|---|---|---|
| `2956feff4` | finding 1 (HIGH), code comment sites | `engines/qfn/include/strata/prefill/moe_mmq.hpp`, `engines/qfn/src/prefill/mmq_kq_loader.cpp` |
| `b3f605447` | finding 1 (HIGH), the docs row | `docs/SETTINGS.md` |
| `528d4adc8` | findings 1-7, the card script | `scratch/i4-mmq-direct-verify/run.sh` |
| `b665f466f` | finding 1 residue: the general cost sentence in `direct_mode()`'s comment | `engines/qfn/include/strata/prefill/moe_mmq.hpp` |
| `1e085208a` | findings 1, 2, 6 + the report's shifted loader line citations | `REPORT-i4-mmq-direct-verify.md` |
| `a5ff1ebf8` | finding 1's citation accuracy: the card script header's loader line numbers | `scratch/i4-mmq-direct-verify/run.sh` |

## Finding -> what changed

### 1 (HIGH) - `=2` does NOT open the two kq libraries on a no-K-quant model; it is not a cache-fair reference there

Fixed at every claim site the review named, and the script's verdict now rests on the right evidence.

The corrected claim, verified against the code before writing it: `mmq::tab_fits` - the `=1`-only trigger that
leads to `open_lib` (`tab_fits` -> `tab_has_type` -> `kq::tab_has` -> `available()` -> `lib()` -> `open_lib`) -
is called only inside `prefill.cpp:1452`'s `direct_mode() == 1` block (the call at `:1458`), so `=2` never
reaches it through that path; `kq_ok()` - the other path to `open_lib` - is reached only from `supported()`'s
K-quant cases (`moe_mmq.cu:427-428`), and the Q8_0 case (`moe_mmq.cu:414`) returns true directly without it.
So on a no-K-quant model nothing calls `open_lib` at `=2`: the arm opens neither library and sizes the SAME
cache as `=0` (only the 256 B/slot guard differs). `=2` is the cache-fair reference only where the model asks
`strata_kq` (a K-quant format), where `kq_ok() -> available() -> lib()` opens both libraries with or without
the switch.

- `2956feff4` - `moe_mmq.hpp`'s `direct_mode()` comment and `mmq_kq_loader.cpp`'s `open_tab` comment now carry
  the qualified claim (cache-fair ONLY on a K-quant-asking model; on a no-K-quant model the `=0`-vs-`=1` cache
  lines are the evidence). Comment-only; `g++ -std=c++17 -Wall -Wextra -fsyntax-only` clean on the header.
  The loader was NOT recompiled: its CUDA headers live outside the worktree and this run stays inside it - the
  diff is comment lines only.
- `b665f466f` - the header's general sentence no longer reads as if `=2` always costs the libraries: "what =1
  costs decode (and what =2 costs on a model that asks K-quant) is the expert cache".
- `b3f605447` - `docs/SETTINGS.md`'s row: `=1` opens the libraries; `=2` is the cache-fair reference only on a
  K-quant-asking model, and on a no-K-quant model sizes the same cache as `0`.
- `528d4adc8` - `run.sh`: the header's task summary, the printed rows, the verdict rules and the summary's
  reading text all carry the corrected claim. The verdict's mechanism evidence is now the `=1`-vs-`=0` cache
  lines (=1's smaller by the libraries' device code, with =1's decode ~-4 % and read ~+6 %), and the old
  "=2's decode delta ~0 refutes the cache theory" rule is gone - on a Q8_0 box that delta is ~0 by
  construction. New summary flag: when the `=2` arm opened no library AND its cache equals the `=0` arm's, the
  script prints that the `=2` A/B is void on this model and to read the `=1`-vs-`=0` cache lines instead (the
  review's suggested fix (b); the `=2` row was kept rather than dropped - it is still the cache-fair control on
  a K-quant model, and the flag tells the manager which box he is on). The refutation rule is now: `=1` and
  `=0` cache lines EQUAL while their decode deltas differ -> the cache theory is wrong, stop and re-read.
- `1e085208a` + `a5ff1ebf8` - `REPORT-i4-mmq-direct-verify.md`: section 4's mechanism item (the `=1`/`=2` -> `tab_fits`
  claim, wrong for `=2` under EVERY model), the "Why `=2` is the reference" paragraph (retitled "What `=2` can
  and cannot serve as", with the correction disclosed), the magnitude/refutation paragraph, section 5's
  commit descriptions and verdict rules, the plan-status table row, and open questions 1-2. Both also refresh
  the `mmq_kq_loader.cpp` line citations the comment-fix commits shifted (the report's `:145`/`:109-147`/`:70-76`
  -> `:152`/`:116-154`/`:70-78`; the card script header's `:73-107/145` -> `:80-114/152`).

### 2 (MEDIUM) - "exactly three call sites" undercounts

Fixed in the two live documents (`528d4adc8` for `run.sh`'s header, `1e085208a` for the report's section 3):
no `mmq::Context::run` call site is decode-side - seven in `prefill.cpp` (`:2215`, `:5438`, `:5450`, `:5517`,
`:5528`, `:5782`, `:5811`, all inside `Prefill`'s chunk walk / layer-split stage paths), plus `gemm.cu:1565`
(`Gemm::native_mmq`, HIP-only, behind the separate `SAGUARO_DENSE_MMQ` switch) and the bench/parity harnesses
(`mmq_expert_bench.cpp:92`, `mmq_nvfp4_parity.cpp:96/204/212`, `mmq_qwen4_parity.cpp:85`); `verify.cpp`/
`mtp.cpp` launch no MMQ (mtp.cpp's one "MMQ" hit is a GGUF-layout comment at `:453`). Re-verified by grep
before writing. The substantive conclusion is unchanged - every caller is a prompt-engine path or a test
harness, none decode-side. NOT fixed: commit `46669f94f`'s (and `cdb93d8ec`'s) message carries the wrong
count - rewriting published history for a message is worse than the corrected files; the review's own note
lists the message only as a citation site.

### 3 (LOW) - `run.sh` reads `OUT` but never passes it through

Fixed (`528d4adc8`): the env var is now honored - when `--out` was not given as an argument, `OUT=dir` adds
`--out dir` to the sweep's args (an `OUT_SET` flag distinguishes "given" from "computed default"). Verified
off-card: `OUT=scratch/fix-test/dirA ... --dry-run` prints `out: scratch/fix-test/dirA` in both run.sh's line
and the sweep's plan line. The header's Env list documents `OUT`.

### 4 (LOW) - `--report-only` without `--out` gets a fresh empty folder

Fixed (`528d4adc8`): `--report-only` with neither `--out` nor `OUT=` now fails before the sweep runs, with a
message saying why (the sweep's report mode would find no `runs.jsonl` in a fresh folder). Verified: bare
`--report-only` exits 1 with the FAIL message; with `OUT=` or `--out` it proceeds.

### 5 (LOW) - no trailing newline at EOF

Fixed (`528d4adc8`): the file now ends with a newline (`od -c` confirms).

### 6 (NIT) - ambiguous CMake citation

Fixed (`528d4adc8` for `run.sh`, `1e085208a` for the report): both now name `engines/qfn/CMakeLists.txt:104-112`
(the top-level `CMakeLists.txt:104-112` is the oneMKL block). The report's "top `CMakeLists.txt:2616-2617`"
citation for the `SAGUARO_MMQ_TAB_TYPES` flags already said "top" and is unchanged.

### 7 (NIT) - the VARIES flag compares exact tuples

Fixed (`528d4adc8`): the flag now compares each arm's cache SLOT COUNTS (`sig()`), not the exact
(card, slots, GiB-string, which-log-line) tuple, so a run logging the cache in the other line's format or a
different GiB rounding no longer flags spuriously. Verified over a synthetic folder where one `=1` run logs the
stage line (4.18 GiB) and another logs only the auto line: no flag, while a genuine slot-count change
(1228 vs 1220) still flags VARIES and exits 1 without touching the sweep's rc. Remaining limitation, accepted:
a run that only reached the auto line carries one entry where a stage-line run carries one per card, so a
stage-vs-auto mix across an arm's runs still flags - that mix means one run never reached the split line, which
is worth a look, and the displayed cache lines still show exactly what each run logged.

## Tests run here (CPU-only, one at a time, `nice -n 19`; no GPU of any kind)

1. `g++ -std=c++17 -Wall -Wextra -fsyntax-only` on `engines/qfn/include/strata/prefill/moe_mmq.hpp`
   (standalone TU): **clean** after both comment commits (only the expected `#pragma once in main file` note).
   `mmq_kq_loader.cpp` NOT recompiled - its CUDA headers are outside the worktree; its diff is comment lines.
2. `python3 tools/test_settings_doc.py`: **Ran 5 tests ... OK** (after the SETTINGS.md row fix).
3. `python3 tools/test_p40_sweep_disk.py`: **Ran 13 tests ... OK** (`p40_sweep.sh` untouched by these fixes;
   run to confirm the sweep the card script drives is still the tested one).
4. The card script off-card (`528d4adc8`): `bash -n` clean; `OUT=`-env and `--out` both reach the sweep's plan
   (dry run over a fake config, 30 runs at PAIRS=5, exits before the card guard); `--report-only` without
   `--out` fails with its message; the full report-only path end-to-end over four synthetic run folders under
   `scratch/fix-test/` - a Q8_0 box (=2 no library, = =0's cache) prints the void flag, exit 0; a K-quant box
   (=2 opens the library, = =1's cache) prints no void flag; a genuine slot-count variance flags VARIES and
   the summary's NOTE appears without touching the sweep's rc; a same-slot-count/different-GiB-or-format pair
   no longer flags. The tested summary block is byte-identical to `run.sh`'s heredoc (diffed).

## GPU tests left to the manager (none run here - the cards serve other work)

1. **The card script** `scratch/i4-mmq-direct-verify/run.sh` on the 2x P40 split (Qwen4 Q8_0, `--spec 3`),
   the config's own settings, 5 pairs, `--warm` if the box alternates states as night 2 showed. The verdict
   rules are now in the script's header and in REPORT section 5: the `=0`-vs-`=1` cache lines are the
   mechanism's evidence on this Q8_0 box; the summary flags a void `=2` A/B, a library that failed to open, or
   a cache that varies across an arm's runs.
2. **The build check** before measuring: the engine's CMake log carries `SAGUARO_MMQ_TAB on: pointer-table MMQ
   in strata_kq_tab for q4_k;q5_k;q5_1;q6_k;q8_0` and `libstrata_kq.so` + `libstrata_kq_tab.so` sit beside the
   engine (a build without the tab makes every DIRECT run a no-op - the summary's "is ignored" line catches it
   per run).
3. **`prefill_mmq_tab_test`** (the pointer table's bitwise gate, sm_80+, exit 77 below) plus the card run's
   identity gate (`identical 5/5` for the `=1` and `=2` arms) - unchanged by this work, but the exactness
   evidence for the switch.

## Disclosures

- No GPU run of any kind: no engine, no CUDA/HIP test binary, no `nvidia-smi` (not even a query), no nvcc
  build. The off-card compile check is a host-compile of a comment-changed header.
- Worktree discipline - two process slips, both inside or trivially recoverable, disclosed as required:
  (1) one command redirected its output to `/tmp/o` before the slip was caught (a single `grep -c` read it
  back); the follow-up `rm /tmp/o` was refused by the sandbox as an external path, so the file may still exist
  outside the worktree - no content beyond the script's own dry-run stdout is in it, and nothing else outside
  the worktree was read, listed or written. (2) one `cd scratch/fix-test` during test-folder setup (inside the
  worktree); every later command used relative paths, no `cd` at all. No `git stash`, no `pkill -f`/`pgrep -f`,
  no sub-agents; scratch files under `scratch/` only (`scratch/fix-test/`: the fake config, the four synthetic
  run folders, the extracted summary).
- `serve/qfn_engine.py` untouched (no `engines/qfn/serve/server.py` change, so no re-extraction owed). The
  PLAN left uncommitted per the plan's own rule; this FIX-REPORT and the card script are force-added past the
  shared `info/exclude` (FIX-REPORT.md at line 43, `REPORT-*.md`, and the gitignored `scratch/`) - the house
  way the branch's own commits recorded.
- Named-path commits only (`git add` / `git add -f` of the changed files, never `-A`), no Co-Authored-By /
  Claude-Session / Assisted-by lines.