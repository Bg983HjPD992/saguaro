# REVIEW-RESULT - i6-vision-qwen4-pretokenizer

**Verdict: MERGE-WITH-NITS** - no correctness bugs; the fix is small, well-reasoned and well-tested, and the
feature-OFF path is byte-identical. The nits below are a stale file-header comment, one loose citation in the
report, and a disclosed pre-existing flaky dash test. Reviewed `git diff
43e74dacfd1219a81cd25ef7a83c954af942b057..HEAD` (3 files: engines/qfn/tools/vision/gguf_meta.h,
engines/qfn/tools/vision/gguf_meta_test.cpp, the REPORT) against PLAN-i6-vision-qwen4-pretokenizer.md and
REPORT-i6-vision-qwen4-pretokenizer.md. No GPU touched; no code edited; CPU-only checks only.

## What the change does

vision-qfn printed `error loading model vocabulary: unknown pre-tokenizer type: 'qwen4'` at every start (issue
#4) because a Qwen4 GGUF carries `tokenizer.ggml.pre = "qwen4"`, a name the pinned llama.cpp
(3cf03257f, setup.py:29) does not know; the first vocab-only load of the header copy failed and the built-in
`"default"` retry (gguf_meta.h:169) then carried it. The fix adds `pre_rewrite()` (gguf_meta.h:69-72) and applies
it in `copy_meta` to `tokenizer.ggml.pre` (gguf_meta.h:101-108): `"qwen4"` is rewritten to `"qwen35"` in the
header copy so the first load succeeds. The `"default"` fallback stays for names the pin still does not know.

## The brief's checks, with file:line

**Correctness.** Sound. `pre_rewrite` (gguf_meta.h:69-72) maps only `"qwen4"` -> `"qwen35"`, empty otherwise. In
`copy_meta` the rewrite is applied only on the first attempt (`pre == nullptr`, gguf_meta.h:103-106); the retry's
explicit `pre` still wins (gguf_meta.h:102), so the `"default"` fallback is preserved (gguf_meta.h:169-172). The
only callers of `copy_meta` are the two attempts in `strata_open_text_model` (gguf_meta.h:166, :169) and the only
caller of `pre_rewrite` is gguf_meta.h:104 - no other path is affected. `"qwen35"` is the right name: the vendored
reference maps it to the same pre-tokenizer type (`ref/upstream-llama.cpp/llama-vocab.cpp:2266-2268`,
`tokenizer_pre == "qwen35"` -> `LLAMA_VOCAB_PRE_TYPE_QWEN35`, `clean_spaces = false`), and that file holds no
`"qwen3"`/`"qwen4"` strings (grep count 0). llama.cpp PR 33626 gives qwen4 Qwen3.5's split plus `ignore_merges`
(tools/strata_tokenizer.py:182-184, :553-554); the pin's `"qwen35"` path does not set `ignore_merges`, but the
picture reader tokenizes no text of its own - only `mtmd_default_marker()`, an exact-match special token
(engines/qfn/tools/vision/strata_vision.cpp:273-274, :316-317) - and the token->id list is identical whatever the
pre type, so the difference is unobservable here. The report discloses this (REPORT:109-112).

**Feature OFF unchanged (byte-identical).** Confirmed. The old line wrote
`pre && key == "tokenizer.ggml.pre" ? pre : v.c_str()`; the new code builds `value = v` and only diverges when
`key == "tokenizer.ggml.pre"` AND `pre == nullptr` AND `v == "qwen4"` (gguf_meta.h:99-108). For every other key,
for the retry (`pre` given), and for any `pre` value other than `"qwen4"`, `value` ends equal to `v` (or `pre`),
so `gguf_set_val_str` receives the same bytes as before - the sole behavioural change is the intended qwen4 ->
qwen35 rewrite. A non-Qwen4 GGUF's header copy is byte-identical to the base.

**Locks / threads / stdout.** N/A: no new locks, no new threads, no new output. `pre_rewrite` is a pure inline
function; `copy_meta` runs synchronously on the reader's thread; the temp-file naming and the `how` string are
unchanged. The test's `printf`s are sequential and single-threaded.

**Generated file.** serve/qfn_engine.py is not in the diff (`git diff --name-only` lists only the two C++ files
and the REPORT) - the generated-file rule is vacuously satisfied.

**Tests that really exercise the change.** The new case (gguf_meta_test.cpp:114-132) writes a fixture whose `pre`
is `"qwen4"` (gguf_meta_test.cpp:43, :58, :117) and asserts `strata_open_text_model()` opens it with
`how == "header only"` (gguf_meta_test.cpp:128) and sees the whole vocabulary (:127). That check genuinely
discriminates old from new: a first-try open leaves `how` at `"header only"` (gguf_meta.h:168), whereas the old
path (or a pin that did not know `"qwen35"`) would fall back to `"header only, its pre-tokenizer read as default"`
(gguf_meta.h:171) and fail the check - so the test also guards the central claim that the pin reads `"qwen35"`.
It cannot be run in this worktree: the pinned llama.cpp (engines/qfn/third_party/llama.cpp) is gitignored and
fetched at build time (GIT_TAG 3cf03257f, engines/qfn/CMakeLists.txt:1889), so there is no libllama to link here.
The coder syntax-checked against stubs (scratch/stubs/, gitignored); I reproduced `g++ -fsyntax-only -std=c++17
-Wall -Wextra` on gguf_meta_test.cpp - clean, no warnings. The real build/run is CPU-only and left to the manager
(see below). The plan's own test bar - `tools/test_setup_*.py` and any serve tests touched - is met: I reran all
16 test_setup modules one at a time and every result matches the report (table below). No serve tests were touched
(a C++-only change), so none were run.

**No paths outside the repo, no secrets.** The diff introduces no external paths and no secrets. The reader's temp
meta file uses `TMPDIR`/`TEMP`/`TMP`/`/tmp` (gguf_meta.h:159-162) - pre-existing, unchanged, and a runtime temp
location, not a repo-external dependency. The test writes only under its `dir` argument (gguf_meta_test.cpp:87,
:115) and removes each file. No commit carries attribution lines (checked `git log` for Co-Authored/Claude/
Assisted-by: none).

## The pin-reads-"qwen35" evidence chain (the one risky claim)

The report's bullet at REPORT:33-35 cites `ref/upstream-llama.cpp/llama-vocab.cpp` as "the pin"; that copy is
vendored from 272aad8b9 (2026-09-30, ref/upstream-llama.cpp/README.md), which is newer than the pin 3cf03257f
(2026-09-20, setup.py:29), so it corroborates but is not the pin itself. The pin's behaviour is nonetheless
established empirically, and the report cites that separately (REPORT:36-38): Qwen3.8-Flash-Next's GGUFs carry
`pre = "qwen35"` (tools/strata_tokenizer.py:4), the initial import 01529aaa8 pins the same 3cf03257f
(01529aaa8:setup.py:46), and the 2026-09-24 vision bench (01529aaa8:bench/results/2026-09-24-vision/vision.md,
`--vision alone: same tokens: yes`) loaded that text model straight through the pin's vocab-only loader
(01529aaa8:tools/vision/strata_vision.cpp:76-77 - no header-copy retry existed then) and pictures worked. A direct
vocab-only load with no retry would have failed had the pin refused `"qwen35"`. Combined with the new test's
`how == "header only"` guard, the claim is well-supported.

## Findings by severity

**Nits (none block merge):**

1. Stale file-header comment - engines/qfn/tools/vision/gguf_meta.h:10-11 still reads "A pre-tokenizer newer than
   this llama.cpp (Qwen4's "qwen4" at the engine's pin) is read as "default"". After this change `"qwen4"` is
   rewritten to `"qwen35"` and read as QWEN35 on the first try (gguf_meta.h:69-72, :101-108); the `"default"`
   fallback (gguf_meta.h:169) now catches only names the pin does not know at all. The report says "header and
   fallback comments updated" (REPORT:47-48): the fallback comment (gguf_meta.h:169) and the new `pre_rewrite`
   comment (gguf_meta.h:65-68) were updated, but this file-header block was not. Misleading, harmless - the code
   is correct.
2. Loose citation - REPORT:33-35 attributes the `"qwen35"` -> QWEN35 mapping to "the pin" via
   `ref/upstream-llama.cpp/llama-vocab.cpp`, which is a later snapshot (272aad8b9, 2026-09-30) than the pin
   (3cf03257f, 2026-09-20). The conclusion stands on the empirical Flash-Next bench the report cites at
   REPORT:36-38; tightening the wording would attribute the pin's behaviour to that bench rather than the newer
   reference.
3. Flaky dash test (pre-existing, unrelated) - on my first run of `tools.test_setup_dash` a 4th failure appeared
   (`test_only_maya_s_tabs_and_starting_maya_before_it_runs`, tools/test_setup_dash.py:650, a "Starting Saguaro"
   startup-line race) that did not reproduce on re-run (only the 3 braille-golden failures). It is a pure-Python
   UI-timing test, untouched by this C++-only change, and was also seen once in the prior review (d74c7e3fe). The
   report's "3 failures" is accurate for a clean run.

## What I ran (CPU only, one module at a time)

`g++ -fsyntax-only -std=c++17 -Wall -Wextra -I scratch/stubs -I engines/qfn/tools/vision` on
gguf_meta_test.cpp - clean, no warnings (reproduces the coder's claim).

`/opt/llm/saguaro/.venv/bin/python -m unittest tools.test_setup_*`, one module per invocation:

| module | result | report |
| --- | --- | --- |
| tools.test_setup_qwen4 | 97 OK | 97 OK |
| tools.test_setup_qfn | 169 OK (skipped=1) | 169 OK (skipped=1) |
| tools.test_setup_amd | 37 OK | 37 OK |
| tools.test_setup_buildlog | 6 OK | 6 OK |
| tools.test_setup_dash | 45 run, 3 failures (braille goldens; +1 flaky startup-race on first run only) | 45 run, 3 failures |
| tools.test_setup_download | 2 OK | 2 OK |
| tools.test_setup_ds4 | 83 OK | 83 OK |
| tools.test_setup_hy4 | 35 OK | 35 OK |
| tools.test_setup_ik2 | 69 OK | 69 OK |
| tools.test_setup_intel | 14 OK | 14 OK |
| tools.test_setup_ling | 37 OK | 37 OK |
| tools.test_setup_memlock | 9 OK | 9 OK |
| tools.test_setup_mm3 | 31 OK | 31 OK |
| tools.test_setup_server_settings | 6 OK | 6 OK |
| tools.test_setup_tui | 25 OK | 25 OK |
| tools.test_setup_vswhere | 10 OK | 10 OK |

The 3 dash braille-golden failures (D.spark's output vs G.braille's, e.g. `⣴⣸⣄⢰⣤⣦⣇⣰` vs `⠔⡈⢄⠐⠤⠢⠁⡐`) are
pre-existing on this base and cannot come from this change: the commit touches two C++ files only, no Python
imports them, and the failures are pure-Python character mismatches (the prior review d74c7e3fe proved them
base-side). Every row matches the report.

## Left for the manager (needs the fetched pin or a GPU)

1. Build and run `strata-vision-gguf-test` (engines/qfn/tools/vision/CMakeLists.txt:172) against the fetched pin
   3cf03257f. CPU-only - it writes small GGUFs and loads them vocab-only. Expected: GGUF-META PASS, with the new
   qwen4 case (gguf_meta_test.cpp:114-132) showing that llama.cpp refuses the raw file and that
   `strata_open_text_model()` opened the copy on the first try (`how == "header only"`). This is the build that
   turns the syntax-check into a real green.
2. A start-log check on a Qwen4 machine (the tester's 2xP40 box, or tools/qwen4/vision_smoke.py): start with
   `--vision` on a Qwen4 GGUF; the "unknown pre-tokenizer type" line must be gone and a test picture must still be
   described correctly through the server (issue #4's own check). Also confirm Qwen3.8-Flash-Next (`pre =
   "qwen35"`) is unchanged: first-try load, pictures fine.
3. For a 1.3.1 release: this is a C++ change, so vision-qfn must be rebuilt (the tester's picture reader builds in
   ~2.5 min per issue #3).

## Open questions

- The 3 dash braille-golden failures (and the occasional 4th startup-race flake) pre-date this work and deserve
  their own look; they are not regressions from this branch.
- The pin does not know `"qwen3"` either (no such string in ref/upstream-llama.cpp/llama-vocab.cpp); a future GGUF
  carrying it would still print the error and ride the `"default"` fallback. `pre_rewrite()` (gguf_meta.h:69-72) is
  the place to add such a name once the pin's type for it is known - as the report notes (REPORT:106-108).