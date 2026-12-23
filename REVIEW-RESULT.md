# REVIEW-RESULT - settings-quality-page-2

MERGE-WITH-NITS

Reviewed `git diff 78168d5bc0bc525fa4c6844ba129ff951dd19d36..HEAD` (13 files, +1466/-269) against
PLAN-settings-quality-page-2.md and REPORT-settings-quality-page-2.md. Read-only review; nothing but this
file was written (temp output under scratch/).

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not in this tree; the diff changes no
SPEC-named rule).

## Plan conformance

| # | Plan item | Status |
| --- | --- | --- |
| 1 | `data/setting-measurements.json` + a small schema (setting, value, model, quant, card class, speed figure, KL vs the same-setting repeat floor, top-1 agreement, date, commit, who; a field the run or document did not record reads "not measured", never a guess) | done - `cb46726a7e` (file + schema in `tools/setting_measurements.py`, NOT_MEASURED marker, card-class/workload/origin vocabularies); file carries its own `fields` map |
| 2 | `tools/qfn/kl.py`, `tools/qfn/speed.py` and the card-window runner's result lines get an option that appends a row (one writer function, tests on a fake result) | done - `608b348988`: `append_row` is the one writer (normalise, append, validate whole table, temp file + rename); `--record` wired into `kl.py compare` (tools/qfn/kl.py:594), `speed.py` (tools/qfn/speed.py:213) and `tools/gate/run.py` (tools/gate/run.py:920, refused before measuring at tools/gate/run.py:884); no option takes a number; 21 tests feed fake results |
| 3 | Fill it ONLY from numbers already in the repo's docs / CHANGELOG with their source noted; leave out anything whose conditions are not written down | done - `9dc0481927`: 7 documented rows, each with source and conditions; `docs/USING.md`'s card-class-less near-tie counts left out and disclosed (REPORT decision 3); `config/quality.toml` is now the catalog alone and the checker refuses a `measured` table in it (tools/quality_check.py:156) |
| 4 | The page reads it: this server's card class's rows first, else "not measured on your card"; still read-only | done - `11c4e65f5a`: `serve/quality.py` joins catalog with the table (`measurements_error` degrades, never a 500), `serve/web/quality.js` orders by class token and says "not measured on your card (sm_61)"; Turbo keeps its own section; nothing on the page writes |
| - | serve tests, the page-logic tests, repo_tidy, REPORT | done - all run (below); REPORT-settings-quality-page-2.md committed (`76e59aec94`, updated by `2f7e156d98`) |

No plan item is unaddressed or put off by the coder.

## Tests I ran myself (one at a time, CPU only)

| command | result |
| --- | --- |
| `python3 -m unittest tools.test_setting_measurements` | 21 tests, OK |
| `python3 -m unittest tools.test_quality_check` | 27 tests, OK |
| `python3 -m unittest serve.test_quality` | 13 tests, OK (with `/opt/llm/saguaro/.venv/bin/python`; the system `python3` lacks jinja2 - pre-existing environment fact, not a branch defect) |
| `python3 tools/quality_check.py` | OK - 9 settings, 7 measurements |
| `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | **rc 0**, clean: app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 (log: `scratch/hip-syntax-check-review.out`) - matches the coder's run |
| `python3 -m unittest tools.test_repo_tidy` | FAIL - **pre-existing**, see finding N4 |

CUDA build: the plan names none and the diff touches no CUDA/HIP source (Python/JS/JSON/TOML only); the
HIP syntax check above compiles the whole GPU source tree for gfx1201, so there was nothing CUDA-side to
build on this branch. No GPU test was run; none is required (below).

## Checks from the brief

- **Feature OFF unchanged:** `--record` is opt-in in all three tools; without it the compare/sweep/gate
  paths are byte-identical to before (the only unconditional additions are imports and the argparse
  group). The endpoint's new shape (`measurements_error`, card-class token) is plan item 4's own change,
  not a regression; the catalog's keys/kinds/defaults are untouched.
- **Locks/threads/stdout:** no new locks, threads or stdout writers; the one writer is atomic
  (temp file + rename, tools/setting_measurements.py:236-253) and refuses a row that would make the
  table unreadable before writing.
- **Generated file:** `serve/qfn_engine.py` is not in the diff and untouched (note N3 on the report's
  claim about it).
- **Tests exercise the change:** yes - schema, refusals, the writer's append/create/refuse, each tool's
  `--record` fed a fake result, the join, both load failures, the class mapping, and the page module
  rendered in Node. No assertion was weakened; the moved quality-check tests were re-expressed against
  the new file, not dropped.
- **Paths/secrets:** tests write only under `scratch/`; no absolute paths or secrets in the diff (the
  HIP command's toolchain paths are the harness's own).

## Findings

### Correctness (medium/low)

- **N1 - `CLASS_PATTERNS` mislabels three card families** (serve/quality.py:44-52, new in this diff):
  `v100` maps to `sm_80` (V100 is Volta, `sm_70` - the file's own `CLASS_LABELS` says "Volta (sm_70)");
  `6800`/`6900` map to `gfx1100` (RX 6800/6900 are RDNA 2 = `gfx1030`; `gfx1100` is RDNA 3); `780m`
  maps to `gfx1151` (Radeon 780M is gfx1103). Display-only and inert today (no table row exists for
  sm_60/sm_80/gfx1100/gfx1151, so a mislabelled box sees "not measured on your card" either way), but
  once rows exist for those classes the page would put another class's rows first and mark them
  "(this server)". Worth a one-line fix before any of those classes gets a row; not merge-blocking now.

### Nits

- **N2 - `gate_row` stores the git *tree* hash in `commit`** (tools/gate/run.py:986): the schema says
  `commit` is "a git sha, or a release"; `result["tree_stamp"]` is the checkout's git-tree hash
  (tools/gate/run.py:271). Same checkout, but a reader cannot `git show` it. One word of doc or a
  `rev-parse HEAD` would settle it.
- **N3 - the report's claim "the file does not exist in this tree" is wrong** (REPORT line 6):
  `serve/qfn_engine.py` does exist here; it is simply untouched by this work, which is the point that
  matters. No action beyond the record.
- **N4 - `tools.test_repo_tidy` fails, pre-existing**: the base tree already tracks
  `REPORT-settings-quality-page-1.md` and `REVIEW-RESULT.md` (verified with `git ls-tree` at the base),
  and the coder force-added this report as part 1's was. The test asks that task files be dropped at the
  merge - the manager's step, disclosed by the coder, not this branch's defect.
- **N5 - no trailing newline** at the end of `tools/setting_measurements.py` and `config/quality.toml`.

### Left for the manager (no GPU work is required by this plan)

- Optional real-card exercise of the writer, if wanted: `tools/qfn/kl.py compare ... --record ...` and
  `tools/gate/run.py G2 ... --record ...` (REPORT's closing section). Neither changes a verdict; neither
  writes without `--record`.
- The report's four open questions (USING.md near-tie counts, mtp/drafting one row or two, speed as
  absolute vs percentage, repo_tidy's tracked files) are decisions, not defects; none blocks the merge.

## Verdict

MERGE-WITH-NITS - all four plan items done and committed, every named test run and passing on CPU, the
HIP check clean, the writer gated and atomic, the page read-only. N1 is the only finding worth fixing
before those card classes get rows; the rest are nits. Pushing is the manager's job (not done here, by
design).