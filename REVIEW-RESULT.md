# REVIEW-RESULT - pr-35-37 (GitHub PRs #35 #36 #37 into rc2, a test for each)

MERGE-WITH-NITS

Reviewed `git diff 7458d3eaa461d800468b096233225c22f4a5a225..HEAD` (8 commits, 16 files, +1186/-60) against
`PLAN-pr-35-37.md` and `REPORT-pr-35-37.md`. Read-only: no code edited, nothing committed but this file.

Rules checked: none touched

## What I ran myself (CPU only; no GPU test binary, no engine, no nvidia-smi)

| Check | Command | Result |
|---|---|---|
| CPU build | `cmake -S engines/qfn -B scratch/build-cpu -G Ninja -DCMAKE_BUILD_TYPE=Release -DSAGUARO_BUILD_TESTS=ON` + `ninja -j 12` (tree under `scratch/`, as the coder left it) | rc 0, up to date with HEAD (`scratch/review-cpu-configure.log`, `scratch/review-cpu-build.log`) |
| ctest | `ctest --test-dir scratch/build-cpu -j 8` | **157/157 passed, 0 failed**, the same 4 pre-existing skips (`expert_multi_test`, `native_hadamard_test`, `tq_cpu_parity`, `tq_cpu_parity_avx2`); the four new/extended tests pass: `admit_queue_test`, `admit_pics_test`, `admit_text_parity_test`, `vlen_preempt_test` (`scratch/review-ctest.log`) |
| HIP syntax check (never deferred) | `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | **rc 0** - 646 files "HIP compiles clean for gfx1201" (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192, tests 75, tools 2), stderr empty (`scratch/review-hip.out`, `scratch/review-hip.err`) |
| CUDA build of saguaro-qfn | `cmake -S . -B scratch/build-cuda ... -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DSAGUARO_QFN=ON` + `ninja -j 12 saguaro-qfn` | **rc 0**, `scratch/build-cuda/qfn/saguaro-qfn` linked (117,822,320 bytes); 8 warnings, all pre-existing kernel code (`moe_fused_iq.cu` unreferenced helpers, `iq_kernels.cu`), none from a diff file (`scratch/review-cuda-build.log`) |
| the new lint's tests | `python3 -m unittest tools.test_hex_escape_lint` | 15 tests, OK |
| the lint on the tree | `python3 tools/lint/hex_escape_lint.py .` | OK (0 offenders); I also fed it a synthetic offender through `scan_text` - it flags `"\x01BGENI "` and passes the split literal and a wide code point |

The coder's disclosed flake (`async_log_test` on the first run) did not recur; my run is 100 %. The four skipped
tests carry `SKIP_RETURN_CODE 77` and are the tree's own, not this change's.

## Plan conformance

| # | Plan item | Status |
|---|---|---|
| 1 | Port #36: all 17 patch hunks landed, rc2's `cvec` argument and its test kept, the fast-lane call in `read_beat.hpp` (~:214) moved with its `std::function` signature, committed with StrikeDeader as author and their message + "(GitHub #36, ported to 1.4)" | done (`dcd2d80076`) - I checked every hunk of `ref/PR36.patch` against the port: all 17 present, the `cvec` parameter kept (`generate.cpp:21382`), author and message exact, the `read_beat.hpp:130/214` signature and call updated |
| 2 | The YaRN move for a picture conversation on the slot path, in its own commit, correct-first-fast-second if the positions cannot be carried | done (`7530612ec2`) - the move carries `j.pos3` as `thw` (`generate.cpp:22849`), with the `carry` guard (`generate.cpp:21954`) keeping a move that could not carry the positions in place |
| 3 | A test per PR without a card: (35) the queue's split literal + the hex-escape lint; (36) the decisions as pure functions in a small header; (37) reclaim holds none / lend holds / reclaim interrupts once | done (`dc20cbecf5`, `be328fe2b5`, `c0d7056d9d`) - `admit_queue.hpp` + 20-check test + `tools/lint/hex_escape_lint.py` + 15 tests; `admit_pics.hpp` + 28-check test, the five named cases all pinned; `vlen_preempt_test` + 7 checks |
| 4 | A TEXT request takes exactly the decisions it took before #36, proven by a table test old rule vs new rule with empty picture keys | done (`0835ab623d`) - `admit_text_parity_test.cpp`, 61 checks, old expressions written out beside `admit_pics` with empty keys; the report's mutation check (6 of 61 fail) is consistent with the table's shape |
| 5 | The Metal window and the other engines' slot paths: look, fix the same fault if it is there | done (REPORT section 5) - the survey is sound: the same `generate.cpp` compiles under `metal_compat`, the other engines' picture lines carry no mark byte, #37's held-reads machinery exists only in QFN; nothing to fix, and `adm_find_short`'s ordering is flagged for the manager, not changed |
| 6 | CPU build, ctest, the HIP syntax check (the plan's never-skip item - I ran it myself), CUDA build `-j 12`; CHANGELOG rc2 section, one line each, thanks to StrikeDeader with the PR number | done (`60314cb0fc` for the CHANGELOG; the builds I re-ran myself, table above) |
| 7 | REPORT-pr-35-37.md: the card tests the manager must run | done (`6f974bc7fc`) - five card tests listed, including the one unmeasured change (the YaRN move) named as such |

No required item is missing or deferred. No test went from "answered" to "refused/fails"; `vlen_preempt_test`
gains checks only; `admit_reuse.hpp`'s diff is comments only (verified: no code line changed). Push is the
manager's job; the branch carries its commits.

## Correctness review (file:line)

- **The port is faithful and the text path is byte-for-byte the old rule.** I walked each changed site: for a text
  request `pics`/`j.imgs` is empty, and `slot_candidate(s.img, {})` = `!s.img`, `state_matches(held, {}, L)` =
  `held.empty()`, `pre_read_eligible({})` = true - the pre-#36 expressions, site by site
  (`generate.cpp:21392`, `21404`, `21505`, `21622`, `21800`, `21824`, `21826`, `21873`, `21877`, `22466`, `23172`).
  `keep_stopped_read`'s `{}` (`generate.cpp:21244`) is only reachable for a text read: `read_stop::kept` returns 0
  for `img` (`read_stop.hpp:45`), so the call returns before the settle. The fast lane's `{}` (`read_beat.hpp:214`)
  is text-only by construction - a picture line never leaves the queue (`admit_queue.hpp:29`, the head loop's break
  at `generate.cpp:23361`).
- **`adm_deepest_slot`'s `no_ids`** (`generate.cpp:21391`, `21400`): a state that is usable but whose conversation
  does not match gets an empty ids pointer, so `pick`'s whole-conversation candidate fails on `is_prefix`'s `L < 1`
  (`admit_reuse.hpp:61`) while its checkpoints are still weighed by `k.images` (`admit_reuse.hpp:92`) - a
  checkpoint shallower than the slot's conversation can still be the source, which is the right shape. The
  `static const` vector inside the lambda is thread-safe-initialized and only ever read empty.
- **The YaRN move** (step 2): `j.pos3` is built by `adm_load_images` (`generate.cpp:21718`) before the level
  decision (`21954`) and for every picture job (the `if (j.r.img)` gate at `21786` refuses on failure); the
  `carry` guard compares `pos3.size() >= resume * 3` against a table of `max_context + 64` cells against a resume
  below `max_context` (the refusal at `21781`), so it cannot fire today and is a documented fallback. The `thw`
  hand-off at `22849` matches the solo path's (`27942`) and the slot reply's (`18915`) exactly, and
  `qsa_rope_move`'s contract (`layer.hpp:562-565`: "thw (host, [cell][3]) ... null: each cell at its index") is
  what the call relies on. `yarn_move` scales the checkpoints it moves (`conv/yarn.hpp:96-103`), as the other two
  callers' moves do. Text jobs: `thw` stays null, `want`/`yarn_to`/`yarn_mv` are the old expressions.
- **Locks, threads, stdout:** no new lock is acquired anywhere in the diff (the `in_mu` guards at `23509` and the
  pump lambda at `21495` are pre-existing and unchanged in shape); the only new output is the one `fprintf(stderr)`
  inside `yarn_move` with the extended `who` (`generate.cpp:22851`) - a single line, no interleaving risk. The
  `holds_reads` block (`generate.cpp:24883`, `24901`) keeps the old `continue`/sleep shape.
- **#37's named decisions:** `holds_reads`/`yields_line` (`vlen_preempt.hpp:29`, `:36`) are identity-level
  wrappers; the real reclaim/lend distinction is at the call site - `generate.cpp:24883` passes `vlen_pending`,
  which is lend-only by construction (`generate.cpp:17450`), and `cy_yield_line` (`admission_parse.hpp:148`) keeps
  `vlen_pending || vlen_cmd` exactly as before. The fix itself is in the base (`7458d3e`); this branch names the
  decisions and tests them, which is what the plan's item 3 asked.
- **The queue's take:** `takes` (`admit_queue.hpp:34`) is the old inline condition exactly, including the
  `unsigned char` comparison of the mark byte; the head-loop break at `generate.cpp:23361` is the old `rfind`.
  The split literal `"\x01" "BGENI "` is 7 bytes, pinned by the test (`admit_queue_test.cpp:77-81`).
- **Generated files:** `serve/qfn_engine.py` is untouched and no `serve/` path is in the diff, so the extractor had
  nothing to regenerate - confirmed against the diff's file list.
- **No paths outside the repo, no secrets:** the diff's only absolute paths are the toolchain locations the review
  brief itself names (HIP/CUDA); nothing reads or writes outside the worktree; no key material.

## Findings, by severity

**Low (for the manager's awareness, nothing to fix here):**

1. `generate.cpp:21835-21836` - the `own_usable` guard the port adds to `from_this` (it is PR #36's own change,
   `ref/PR36.patch` hunk `@@ -22321`) alters one text-path decision in a narrow case: a TEXT request admitted to a
   slot that holds a PICTURE conversation, whose prompt continues a pre-picture text checkpoint. Before, `from_this`
   could be true and the save was skipped; now `own_usable` is false for a text request at a picture slot, so
   `persist_slot(b, false, ..., "another conversation takes the slot")` runs and the picture conversation is saved
   to disk before the overwrite. The direction is the safe one (the conversation is kept, not dropped), and the
   port was required to carry the patch's behaviour, so this is conformant - but it is a text-path difference the
   step-4 parity table (`admit_text_parity_test.cpp`) does not cover, and the report does not list it among its
   open questions. Worth the manager's eye, not a blocker.

**Nits:**

2. `vlen_preempt.hpp:29`, `:36` - `holds_reads`/`yields_line` are tautologies over their arguments; the guarantee
   they name lives in the callers' choice of variable (`vlen_pending` vs `vlen_reclaim_pending`). The tests pin the
   names and the shape, which is all a header-only test can do; fine as the plan asked ("move logic into a small
   header where that is what makes it testable"), but a future caller could pass `vlen_pending ||
   vlen_reclaim_pending` and no test would notice.
3. `admit_reuse.hpp:76` - `pick`'s `images` parameter is now `false` at every call site
   (`generate.cpp:21408`, `read_beat.hpp:214`, the three tests). It is documented as such
   (`admit_reuse.hpp:68-71`) and kept for the tests; a future cleanup could drop it.
4. The report's open questions 1-4 (the ported commit's omitted trailers - forbidden by this run's rules, author
   carried by `--author`; `slot_restore`'s `state_check` still passing `no_pics` at `generate.cpp:21645`, a
   verification print the patch leaves untouched; the lint's CI visibility; `adm_find_short`'s ordering at
   `generate.cpp:21346`) are all honestly disclosed and none is a plan requirement.

## The card tests the manager must run

The report lists them (REPORT-pr-35-37.md, "The card tests the manager must run"): the two-chats-plus-pictures
run on T4 (#35 + #36), the picture chat's resume speed (#36), the encoder stop during three long reads (#37), the
YaRN move for a picture conversation (step 2 - the one change with no measurement behind it), and greedy text
parity at 60K. I ran no GPU test myself, per the run's rules.