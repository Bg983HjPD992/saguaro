# REPORT-i6-vision-qwen4-pretokenizer

Plan i6-vision-qwen4-pretokenizer (issue #4, target 1.3.1). One commit: 5620badf4 on
saguaro/q1-i6-vision-qwen4-pretokenizer (base 43e74dacf). Issues #3 and #4 read (gh api; #4's
line 60 is the tester's log of the error, on 1.2.13 and 1.2.15, "then pictures work"). No GPU
anything here; CPU only, one test module at a time.

## The problem

vision-qfn logged on every start, then worked:

    llama_model_load: error loading model: error loading model vocabulary: unknown pre-tokenizer type: 'qwen4'

Root cause: strata_open_text_model() (engines/qfn/tools/vision/gguf_meta.h) copies a GGUF's
key/value header into a header-only file with no tensors (Qwen4's weights are Strata-private
tensor types TQK6/TQK7 that llama.cpp cannot load), then loads that copy vocab-only. A Qwen4
GGUF carries tokenizer.ggml.pre = "qwen4", a name the pinned llama.cpp
(3cf03257f219afbe7334045ff7c6a06ac68c627d) does not know, so the first attempt always failed
with exactly that error; the built-in retry with pre="default" then carried the load. Pictures
worked, the error printed at every start.

## The change

The header copy now rewrites "qwen4" to "qwen35" before the first load attempt: a new
pre_rewrite() in gguf_meta.h, applied by strata_gguf::copy_meta to tokenizer.ggml.pre (an
explicit pre override - the retry's - still wins). The "default" fallback stays for
pre-tokenizers the pin still does not know.

Why "qwen35" is the right name, not a behaviour change:

- llama.cpp PR 33626 (cited by tools/strata_tokenizer.py in this repo): qwen4 gets Qwen3.5's
  split, LLAMA_VOCAB_PRE_TYPE_QWEN35, plus ignore_merges - the same pre-tokenizer type.
- The pin reads that type from "qwen35": ref/upstream-llama.cpp/llama-vocab.cpp maps
  tokenizer_pre == "qwen35" to LLAMA_VOCAB_PRE_TYPE_QWEN35 with clean_spaces = false (there
  are no "qwen3"/"qwen4" strings in it).
- Proof from this repo's own history: Qwen3.8-Flash-Next's GGUFs carry pre = "qwen35" (the
  initial import commit 01529aaa8's tools/strata_tokenizer.py docstring), and the 2026-09-24
  vision bench loaded the text model directly through the pin and pictures worked.
- No picture change: the only text vision-qfn tokenizes is mtmd_default_marker() - the image
  marker, a special token matched exactly, no BPE split involved; the token-to-id list is the
  same whatever the pre type; every other header key (clip.vision.*, the image token id) is
  copied untouched; the text model's weights are never loaded here. The server's text engine
  is a separate process and is untouched.

## Files changed

- engines/qfn/tools/vision/gguf_meta.h - pre_rewrite(); copy_meta applies it to
  tokenizer.ggml.pre; header and fallback comments updated.
- engines/qfn/tools/vision/gguf_meta_test.cpp - write_fixture() takes the pre-tokenizer name
  (default "default"); a new case writes a fixture whose pre is "qwen4" and checks that
  strata_open_text_model() opens it on the first try (how stays "header only"; the old path
  fell back to "read as default" after printing the error) with the whole vocabulary, and
  notes llama.cpp's own verdict on the raw file.

## Tests run (results)

- g++ -fsyntax-only -std=c++17 -Wall -Wextra on gguf_meta_test.cpp against stub gguf.h and
  llama.h (scratch/stubs/, gitignored): clean, no warnings. The real strata-vision-gguf-test
  cannot be built in this worktree - the pin's llama.cpp (engines/qfn/third_party/llama.cpp)
  is gitignored and fetched at build time - so it is left to the manager, below.
- The whole tools/test_setup_* family, one module at a time with
  /opt/llm/saguaro/.venv/bin/python -m unittest:

| module | result |
| --- | --- |
| tools.test_setup_qwen4 | 97 OK |
| tools.test_setup_qfn | 169 OK (skipped=1) |
| tools.test_setup_amd | 37 OK |
| tools.test_setup_buildlog | 6 OK |
| tools.test_setup_dash | 45 run, 3 failures - pre-existing, see below |
| tools.test_setup_download | 2 OK |
| tools.test_setup_ds4 | 83 OK |
| tools.test_setup_hy4 | 35 OK |
| tools.test_setup_ik2 | 69 OK |
| tools.test_setup_intel | 14 OK |
| tools.test_setup_ling | 37 OK |
| tools.test_setup_memlock | 9 OK |
| tools.test_setup_mm3 | 31 OK |
| tools.test_setup_server_settings | 6 OK |
| tools.test_setup_tui | 25 OK |
| tools.test_setup_vswhere | 10 OK |

- The 3 test_setup_dash failures are the braille sparkline goldens (D.spark's output differs
  from G.braille's); they are pre-existing on this base and cannot come from this change: the
  commit touches two C++ files only, no Python imports them (only strata_vision.cpp and the
  test include gguf_meta.h), and the failures are pure-Python character mismatches.
- No serve tests were touched (the fix is C++-only), so none were run.

## Left for the manager (needs the fetched pin or a GPU)

1. Build and run strata-vision-gguf-test (engines/qfn/tools/vision/CMakeLists.txt) against
   the fetched pin. It is CPU-only - it writes small GGUFs and loads them vocab-only. Expected:
   GGUF-META PASS, with the new qwen4 case noting that llama.cpp itself refuses the raw file
   and that strata_open_text_model() opened it on the first try.
2. A start-log check on a Qwen4 machine (the tester's 2xP40 box, or tools/qwen4/vision_smoke.py):
   start with --vision on a Qwen4 GGUF; the "unknown pre-tokenizer type" line must be gone and
   a test picture must still be described correctly through the server (issue #4's own check).
   Also confirm Qwen3.8-Flash-Next (pre = "qwen35") is unchanged: first-try load, pictures fine.
3. For a 1.3.1 release: this is a C++ change, so vision-qfn must be rebuilt (the tester's
   picture reader builds in ~2.5 min per issue #3).

## Open questions

- The 3 test_setup_dash braille-golden failures pre-date this work and deserve their own look
  (a D.spark / G.braille divergence on this base).
- The pin does not know "qwen3" either; a future GGUF carrying it would still print the error
  and ride the "default" fallback. pre_rewrite() is the place to add such a name once the
  pin's type for it is known.
- PR 33626 gives qwen4 QWEN35 plus ignore_merges; the pin's "qwen35" path is what
  Flash-Next's GGUFs have loaded through since September with pictures working, so no
  observable difference is expected for the vocab-only reader - the manager's picture check
  (2) is the confirmation.