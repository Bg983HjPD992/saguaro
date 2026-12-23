# REPORT-pr-35-37 - GitHub PRs #35 #36 #37 (StrikeDeader) into rc2, a test for each

Plan: `PLAN-pr-35-37.md`. Base: `saguaro/q1-pr-35-37-base` = q1-rc2 + #35 (`fc1969ef29`) + #37 (`7458d3eaa4`),
both already ported with StrikeDeader as the author and kept as they are. This branch adds #36 and the plan's own
work on top. Seven commits, nothing pushed. No `BLOCKED.md` - every step was done here.

## What changed

### 1. PR #36 ported (`dcd2d80076`, author StrikeDeader)

`ref/PR36.patch` is against `release/1.3.x`. 10 of its 17 hunks apply with an offset (`patch -p1 --dry-run` against
the base's own `generate.cpp`: offsets -508 to -801 lines); the other 7 needed hand work:

| hunk | where it landed in rc2 |
|---|---|
| `slot_grid_settle`'s signature + `c.imgs == imgs_below(pics, L)` | `generate.cpp:21171` (offset) |
| its call in `keep_stopped_read` | `generate.cpp:21244` (offset) |
| `adm_deepest_slot`'s signature and body | `generate.cpp:21379` - **kept rc2's `cvec` argument and its test** (`s.cvec == cvec`), the patch's version has none |
| `adm_held`'s call | `generate.cpp:21431` (offset) |
| `adm_saved`'s reader-pool pre-read | `generate.cpp:21505` - rc2 has two lines the patch does not (`wait_turn_save`'s `turn` and its `job.reset()`); both stay, inside the new `imgs.empty()` gate |
| `slot_restore`'s signature and body | `generate.cpp:21548`, `21620` (offset) |
| `own_usable` / `own_pics` | `generate.cpp:21801` (offset) |
| `adm_source` + the held computation | `generate.cpp:21812` - `j.r.img` (bool) becomes `j.imgs` (the keys), `j.r.cvec` kept |
| `from_this` | `generate.cpp:21830` (offset) |
| the resume loop over the slot's checkpoints | `generate.cpp:21869` |
| the `slot_restore` call | `generate.cpp:21886` (offset) |
| the copy-from-another-slot guard (`!j.r.img` dropped) | `generate.cpp:21901` (offset) |
| the two `slot_grid_settle` calls with `j.imgs` | `generate.cpp:22457`, `23158` (offset) |
| the fast lane's `adm_deepest_slot(r.ids, {}, ...)` | **`engines/qfn/include/strata/serve/read_beat.hpp:214`** - the code moved out of `generate.cpp` in P4 unit 16; its `adm_deepest_slot` member's `std::function` signature (read_beat.hpp:130) changed with it |

`admit_reuse.hpp`'s three doc comments that the change makes false were corrected in the same commit
(`Checkpoint::images` is now "the pictures below its end are NOT the request's", `Slot::usable`, `pick`'s `images`).
`pick`'s `images` parameter stays - the admission now passes `false` and the per-state keys do the guarding, and
`admit_reuse_test`'s "a prompt with pictures takes no slot's cells" still pins it.

Committed with `--author="StrikeDeader <46009104+StrikeDeader@users.noreply.github.com>"` (the e-mail in
`ref/PR36.patch`'s From/Author line) and their message plus "(GitHub #36, ported to 1.4)". **The two trailer lines
of the original commit (`Co-Authored-By: Claude Code`, `Claude-Session:`) are NOT reproduced** - this run's rules
forbid them; open question 1.

### 2. The YaRN move for a picture conversation on the slot path (`7530612ec2`, ours)

PR #36's own "Not covered" note: `adm_prepare` did not move a picture conversation to YaRN when it resumes, so one
that crosses the threshold stayed at plain RoPE where it used to be read again from 0.

The move can carry the picture positions, so it does. `adm_load_images` builds the prompt's whole (t, h, w) table
(`j.pos3`, `max_context + 64` cells) *before* the level is decided, and after #36 every state the admission may
resume from carries the request's own picture keys (place and hash), so the cells below its end were written at
exactly those positions. Two changes in `generate.cpp`:

- `adm_prepare:21954` - `want` no longer excludes a picture conversation; a `carry` guard stands in its place, so a
  move that could not carry the positions stays where it is (correct first, fast second) instead of re-rotating the
  cells at the index. The guard cannot fire today (`pos3` is always `max_context + 64` cells against a resume below
  `max_context`); it is there so the fallback is the rule, not an accident.
- the set-up lambda (`generate.cpp:22848`) - `yarn_move` is handed `jr.pos3.data()` as `thw` for a picture job, as
  the solo path hands it `mrope_host` (`generate.cpp:27945`) and as the slot's own reply move (`slot_yarn`,
  `generate.cpp:18915`) already does with the slot's rope. The log line names it ("slot N's picture conversation
  reaches past ...").

No `conversations.limit_reuse(0)` was added: the solo path needs it because it retains into the main context's
cache, and `conversations.retain` is called from exactly one place (`generate.cpp:26629`, `f.slot < 0`) - the slot
path never does.

### 3. A test for each PR

**#35** (`dc20cbecf5`) - `engines/qfn/include/strata/program/admit_queue.hpp` (new): the queue's marks and its one
test, `picture()` / `takes()`, with the literal SPLIT (`"\x01" "BGENI "`). `generate.cpp`'s two sites
(`23361`, `23512`) now ask it. `engines/qfn/src/program/admit_queue_test.cpp` (new, 20 checks): the marked BGENI
line, the marked BGEN line, the refusal, the byte `0x1B` the unsplit escape really produces (a line starting with
it must NOT match), the split literal's seven bytes, and the head loop leaving the picture's line at the front of
the queue while taking the read ahead of it.

`tools/lint/hex_escape_lint.py` (new) + `tools/test_hex_escape_lint.py` (new, 15 tests): every `"\xNN"` literal in
the C-family sources that swallows the character after it fails. The rule: inside a string or a character literal,
a `\x` escape whose run of hex digits is longer than two - unless the run's value is above `0xFF` *and* the
literal ends right after it (a whole code point written out: an emoji, a CJK character). Comments are not scanned
(the sources quote the broken literal in prose), raw strings are not scanned, Python is not scanned (its escape is
fixed at two digits). It passes on the tree today (2006 files scanned, 1.5 s).

**#36** (`be328fe2b5`) - `engines/qfn/include/strata/program/admit_pics.hpp` (new): the decisions #36 added, as
pure functions - `imgs_below`, `state_matches`, `slot_candidate`, `pre_read_eligible`. `generate.cpp` now asks the
header in all six places (`imgs_below`'s lambda delegates to it, `adm_deepest_slot`, `own_pics`, `slot_grid_settle`,
`slot_restore`, `adm_saved`'s pre-read gate). `engines/qfn/src/program/admit_pics_test.cpp` (new, 28 checks) pins
the plan's five: the same tokens with another picture's key are not reused, the same picture is, a picture replaced
in the history is read again (while the conversation before it still is), a text request never takes a picture
slot, and the saved-file path's pre-read gate - plus the slot admission's own `pick` on top of them.

**#37** (`c0d7056d9d`) - `engines/qfn/include/strata/program/vlen_preempt.hpp` gains the two questions the PR
turned on as named decisions: `holds_reads` (only a pending **lend** holds the reads stopped at a piece boundary)
and `yields_line` (a pending lend, or a reclaim's **command**, makes the waiting line yield the step).
`cy_yield_line` (`admission_parse.hpp:148`) and the read loop's held-reads block (`generate.cpp:24883`, `24901`)
call them. `vlen_preempt_test.cpp` gains 7 checks: a pending reclaim holds none of the reads, a pending lend does,
a reclaim's command still interrupts once, and the reproducer's shape - the reads going on at their boundary while
the take-back runs at the settles after them.

### 4. A text request takes exactly the decisions it took before #36 (`0835ab623d`)

`engines/qfn/src/program/admit_text_parity_test.cpp` (new, 61 checks): a table whose rows are the cross product of
what a slot holds (its own pictures, its conversation's length) and what its checkpoints hold, each evaluated twice
- the pre-#36 expressions written out beside `strata::program::admit_pics` with **empty picture keys** - and
compared: is the slot a candidate, may its whole conversation be compared, is its checkpoint's flag the same, and
the source `admit_reuse::pick` lands on. Plus the saved-file path's pre-read and the slot's own state (the settle
and the restore ask the same question).

Not vacuous: mutating `slot_candidate` to always answer yes fails 6 of the 61 (checked, then restored - the file is
byte-identical to the committed one).

### 5. The Metal window and the other engines' slot paths

Nothing to fix; the survey is below.

### 6. CHANGELOG (`60314cb0fc`)

One line each in the **1.4.0-rc2 - fixed since rc1** section, thanks to StrikeDeader with the PR number.

## Files

```
CHANGELOG.md                                                  (rc2 section, three lines)
engines/qfn/CMakeLists.txt                                    (four new test targets)
engines/qfn/include/strata/program/admit_pics.hpp             (new)
engines/qfn/include/strata/program/admit_queue.hpp            (new)
engines/qfn/include/strata/program/admit_reuse.hpp            (three doc comments)
engines/qfn/include/strata/program/vlen_preempt.hpp           (holds_reads, yields_line)
engines/qfn/include/strata/serve/admission_parse.hpp          (cy_yield_line asks yields_line)
engines/qfn/include/strata/serve/read_beat.hpp                (adm_deepest_slot's signature + the call)
engines/qfn/src/program/admit_pics_test.cpp                   (new)
engines/qfn/src/program/admit_queue_test.cpp                  (new)
engines/qfn/src/program/admit_text_parity_test.cpp            (new)
engines/qfn/src/program/generate.cpp                          (#36 port, the YaRN move, the six call sites)
engines/qfn/src/program/vlen_preempt_test.cpp                 (7 checks)
tools/lint/hex_escape_lint.py                                 (new)
tools/test_hex_escape_lint.py                                 (new)
```

`serve/qfn_engine.py` is untouched (no `serve/` path in the diff, so `tools/saguaro/extract_qfn_engine.py` had
nothing to regenerate). No file outside the worktree was read, listed or written; the build trees and the logs are
under `scratch/`.

## Tests run, and their results

CPU only. No GPU, no engine, no `nvidia-smi`, no CUDA or HIP test binary was run.

| What | Command | Result |
|---|---|---|
| CPU build | `cmake -S engines/qfn -B scratch/build-cpu -G Ninja -DCMAKE_BUILD_TYPE=Release -DSAGUARO_BUILD_TESTS=ON` then `ninja -j 12` | rc 0, 377 targets, 5 m 34 s |
| ctest | `ctest -j 8` in `scratch/build-cpu` | **157 tests, 100 % passed, 0 failed**, 4 skipped, 194.6 s (`scratch/ctest.log`) |
| HIP syntax check (never deferred) | `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | **rc 0 - 646 files "HIP compiles clean for gfx1201"** (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192, tests 75, tools 2), 7 m 52 s, stderr empty (`scratch/hip_check.out`, `scratch/hip_check.err`) |
| CUDA build of saguaro-qfn | `cmake -S . -B scratch/build-cuda -G Ninja -DCMAKE_BUILD_TYPE=Release -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=ON -DMAYA_BUILD_TESTS=OFF -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DSAGUARO_QFN=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON` then `ninja -j 12 saguaro-qfn` | **rc 0**, 251/254, `scratch/build-cuda/qfn/saguaro-qfn` linked (117,822,320 bytes), 12 m 58 s. Warnings only, all from pre-existing kernel code (`engines/qfn/src/kernels/cuda/iq_kernels.cu`: unreachable loop, `#pragma unroll` placement, an unreferenced helper) |
| the new lint's test | `python3 -m unittest tools.test_hex_escape_lint` | 15 tests, OK |
| the hex-escape lint on the tree | `python3 tools/lint/hex_escape_lint.py .` | OK (0 offenders, 2003 files) |

The four new/extended C++ tests all pass inside ctest: `admit_queue_test` (20 checks), `admit_pics_test` (28),
`admit_text_parity_test` (61), `vlen_preempt_test` (17). `admit_reuse_test` (13) and `root_batch_test` (20) still
pass against the changed `admit_reuse.hpp`.

**The four skipped tests** are the tree's own, not this change's: `expert_multi_test`, `native_hadamard_test`,
`tq_cpu_parity`, `tq_cpu_parity_avx2` all carry `SKIP_RETURN_CODE 77` and skip themselves on this box (no AVX-512;
the expert fixture `pack/full/experts.bin` is absent - the configure says so).

**One flake, disclosed.** The first ctest run failed `async_log_test` ("a stalled log reader costs the engine no
waiting step", `engines/qfn/tests/core/async_log_test.cpp:215` - a 5 s wall-clock budget for three writers putting
3000 lines past a stalled reader, spinning on `yield()`). It passes alone and on three re-runs (2.0-3.5 s), and
nothing in its dependency set (`src/core/async_log.cpp`) is in this diff. A load flake on a busy box, not this
change. The second run is the 100 % one above.

**One deviation from the stock configure, disclosed.** `third_party/llama.cpp` is absent from this worktree (it is
git-ignored and the setup clones it). Rather than create it, both builds took ggml from the llama.cpp checkout the
CPU configure's own `FetchContent` fetched at the pin: `scratch/build-cpu/_deps/strata_llamacpp-src`, ggml commit
`3cf03257f` - the commit `setup.py` pins and the HIP check was given. No `third_party/` path was created or
modified, and `git status` is clean.

## Step 5's survey: the Metal window and the other engines

**The same literal.** `tools/lint/hex_escape_lint.py` scans every C-family source in the tree (2003 files) and
finds nothing (2006 files). The other engines' picture lines carry no mark byte at all - `src/ling/ling_main.cu`,
`src/ds4/ds4_main.cpp` and `src/metal/serve.cpp` all test `rfind("GENI ", 0)` on the raw line - so no escape can
swallow into them. Python is not affected (its `\x` escape is fixed at two digits); I checked its 12 matches and
every one is deliberate (`b"\x18ftypisom"`, `b"\x7fELF"`, `f"\x00EXC{i}\x00"`, and a docstring quoting a line).

**The Metal window.** `engines/qfn/metal/CMakeLists.txt` compiles the *same* `engines/qfn/src/program/generate.cpp`
(:222), `serve/admission_parse.cpp` (:168) and `serve/read_beat.cpp` (:170) under `metal_compat`, so #35, #36, #37
and the YaRN move reach the Mac build unchanged. `engines/qfn/metal/src/engine/window.cpp` is the decode window -
the kernel side - and holds no admission, queue or RoPE-level decision; the only mrope it carries is the table's
device/host pointers (:147-148).

**The other engines' slot paths.** `BGENI` is the Qwen engine's protocol: outside `engines/qfn` it appears only in
`serve/*.py`'s fake engines and the wire docs. The held-reads-at-a-piece-boundary machinery (`cy_held`,
`SAGUARO_READ_YIELD`) exists only in `engines/qfn/src/program/generate.cpp`. The other engines' vision reclaim
(`src/program/generate.cpp:5561`, `src/ling/ling_main.cu:2134` and `:2235`) calls `vreclaim` and prints
`VRECLAIMED` with no reads held for it, so #37's fault has no second home.

**Within QFN**, every other `vlen_reclaim_pending` site was read and none holds reads: `generate.cpp:24468` and
`:24509` run the step only when nothing is held (`cy_held_n == 0`), `:27535` is a log line, and `:27616` is the
concurrent read's own stop-at-chunk - it runs `elastic_idle` on the card the read just released and resumes from
there, so there is no mutual wait of the kind #37 removed.

**One observation, not changed.** `adm_find_short` (`generate.cpp:21346`) does not skip a `BGENI` line the way the
out-of-line scan a few hundred lines below it does (`:23385`, which tests `r.img`). It is *not* #35's fault - the
line it takes goes through `take()` -> `adm_parse` -> `adm_prepare`, which loads the pictures - but it can pull a
picture's line out of the queue ahead of the reads beside the slots. Left as it is; flagged for the manager.

## The card tests the manager must run

1. **Two chats + pictures on T4** (#35 + #36 together). Four chats at once, each sent one plain-colour picture on
   its second turn while the others read or decode. Every colour stated must be right - before, a red picture came
   back "majoritairement blanche" and a yellow one "the image is blue", and single-request tests passed because
   pictures that happened to be read alone were seen correctly.
2. **The resume speed of a picture chat** (#36). An identical request carrying a picture, ~15,270 tokens: 0 reused
   / 10.6 s before, 15,265 reused / 1.0 s after. And the next turn (~17,495 tokens): 9,818 reused / 6.1 s before,
   15,289 reused / 2.4 s after. Four agents in parallel, 10 turns, with pictures: 858 s and 82 % read again before,
   258 s and 17 % after.
3. **The encoder stop during three long reads** (#37). `SAGUARO_YARN_ELASTIC`'s elastic picture encoder stopping
   (30 s without a picture) while three ~40K-token reads are in flight. Before: a hang in 3 of 3 tries, ended by
   the 60 s stall watch ("no progress for 60 s during a request ..."), every request in flight failing. After:
   0 of 8, and the log shows the expert cache growing back once the reads end.
4. **The YaRN move for a picture conversation** (step 2 - new behaviour, no measurement exists). A picture chat
   that resumes on the slot path and crosses the plain-RoPE limit, `SAGUARO_YARN_ELASTIC` on (the default): the log
   must carry `saguaro serve: SAGUARO_YARN_ELASTIC: slot N's picture conversation reaches past <thr> tokens: ...
   moved to YaRN`, and the answers past the limit must stay coherent. This is the one change here that no
   measurement backs.
5. **Greedy text parity** (#36's own correctness claim, worth re-confirming on rc2): greedy text at 60K identical
   to the official build, 3 of 3 hashes.

## Open questions

1. **The ported #36 commit carries no trailers.** The original's `Co-Authored-By: Claude Code <...>` and
   `Claude-Session: <...>` lines are in `ref/PR36.patch` but were not reproduced, because this run's rules forbid
   those lines in a commit. Authorship is carried by `--author="StrikeDeader <46009104+StrikeDeader@users.noreply.
   github.com>"`. If the manager wants the trailers back, they are one `git commit --amend` away.
2. **`slot_restore`'s `state_check` still passes `no_pics`** (`generate.cpp:21645`) as the `ParkFrom`'s pictures
   for a restored conversation that may now hold pictures. It is a verification print only (`state_verify_on`),
   and PR #36's patch leaves it untouched, so the port does too. Worth a look if state verification is ever run
   against a restored picture conversation.
3. **Should `tools/lint/hex_escape_lint.py` get its own step in `.github/workflows/tests.yml`**, as
   `tools/lint/raw_alloc.py` has? Its test runs in the tools suite either way (discovery picks up
   `tools/test_hex_escape_lint.py`), so this is a visibility choice, not coverage.
4. **`adm_find_short` and a picture's line** (step 5's observation above): is pulling a `BGENI` out of line ahead
   of the reads beside the slots intended? It reads correctly either way; the question is only the ordering.