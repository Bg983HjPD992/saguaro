# REVIEW-RESULT.md - review of setup-model-dir-qwen4 (aaf9e5805a..HEAD)

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff aaf9e5805a..HEAD` (4 commits: 326c1bed5a saguaro.py, d8720bd21f
tools/test_setup_qwen4.py, a6899b474f docs/USING.md, 2e4e2e7bd1 REPORT-setup-model-dir-qwen4.md)
against PLAN-setup-model-dir-qwen4.md and REPORT-setup-model-dir-qwen4.md. Read-only review; the
only file written is this one. No GPU, no engine, no nvidia-smi load: the one test module run
(tools.test_setup_qwen4) had PATH prefixed by scratch/bin (the stub, exit 1), CPU only, one module
at a time; nothing outside the worktree read/listed/written; relative paths only; no sub-agents.

## What was verified clean

- **Correctness of the scan** (saguaro.py:11797-11834): `MI.is_gguf` is safe on a missing file
  (tools/maya_import.py:35-40, OSError -> False), and the name pass only stats/reads after it;
  `file_incomplete({"files": sizes}, p)` (saguaro.py:4552) cannot KeyError here because the
  synthetic dict has no "was" key, so `hf_name` (saguaro.py:2782) returns the path's own name,
  which is a key of `sizes` by construction; the `p in got.values()` guard (saguaro.py:11823)
  stops one file answering two published names; the `hashed` cache (saguaro.py:11816) hashes a
  shared n-gram table once even when two quants both match; both passes emit `[got[n] for n in fs]`
  / `[d / n for n in fs]`, i.e. the catalog's order, the model shard first, as the callers expect
  (`files[0]` is the MTP drafter at saguaro.py:12474 and the vision shard at 12495).
- **Feature OFF is unchanged**: every new path is gated on `a.model_dir` - choose_family's
  EXL3-or-deepseek result for a non-Qwen4 folder is the same return (saguaro.py:3092-3098),
  qwen4_choice's new block needs `not key and a.model_dir` (saguaro.py:11866), qwen4_files_step's
  in-place branch needs `md` (saguaro.py:12004-12012), the fit's `own` needs `model_dir` and no
  `--gguf-dir` (saguaro.py:12409), and qwen4_dir falls back to `models / Q4F.model(m)["name"]` -
  the old `d = models / e["name"]` (saguaro.py:11994; see nit 2 for the recorded-folder branch).
- **Locks / threads / stdout**: no locks added, no threads; the scan's `say(...)` lines
  (saguaro.py:11827) run in single-threaded setup. The `_QWEN4_DIR_SETS` cache (saguaro.py:11773)
  is per process; setup never rewrites a model folder mid-run (the report's open question 4 says
  the same).
- **Generated file**: serve/qfn_engine.py is not in the diff (the four files above are all); no
  regeneration owed.
- **Tests really exercise the change**: ran `tools.test_setup_qwen4` under
  /opt/llm/saguaro/.venv/bin/python with the nvidia-smi stub on PATH: **115 tests, OK** (the 110
  prior plus the 5 new ModelDir cases; log in scratch/review-test-setup-qwen4.log). The new cases
  drive `qwen4_files_step`, `qwen4_dir_sets`, `qwen4_choice`, `choose_family` and `qwen4_dir`
  themselves, assert `offer_download` is never reached with an `AssertionError` side effect, and
  the content case really hashes (dozen-byte files with real sha256s, both catalog readers
  patched); the named case puts the shards in a subfolder, so the repo-top scan is covered too.
- **No paths outside the repo, no secrets**: the test fixtures are made under
  `ROOT / "scratch" / "test-model-dir-qwen4"` (tools/test_setup_qwen4.py:1021); the absolute
  paths in the diff are the user's own report text quoted in the report's prose.
- **Commits**: one per numbered step, each naming only its file (verified with `git show --stat`);
  no Co-Authored-By / Claude-Session / Assisted-by lines in any of the four messages.
- **The report's test_api_doc claim holds**: the failure it describes (the `POST /slots/` family
  with no docs row) is disclosed as pre-existing at HEAD in commit 6b701805b0's own message, and
  the docs/USING.md edit here adds a prose bullet, not a route-table row (docs/USING.md:45-48), so
  it cannot affect that test. Not re-run (the plan names no module; the module guarding the change
  itself was run).

## Findings by severity

### Medium

None.

### Nits

1. **A folder holding two quant sets picks one silently** - `qwen4_in_dir` takes
   `next(iter(sets), None)` (saguaro.py:11844), i.e. the first in catalog order: a repo top with
   UD-Q6_K and UD-Q8_K_XL folders and no `--model` serves whichever the catalog lists first. The
   `ok(...)` line names the quant (saguaro.py:11869) but `--yes` never sees it. Paul's shape (one
   quant per folder) is unaffected; worth a fail-or-ask when `len(sets) > 1`, or a line in the
   report's open questions.
2. **The recorded-folder branch changes a re-setup without the flag, in one case** -
   `qwen4_dir` prefers the previous config's `installer.model_dir` for the same model and quant
   (saguaro.py:11991-11993). For every existing config this equals the old default (the base
   recorded `str(d)` where `d` was always `models / e["name"]`), so behaviour is identical - but
   if the models folder's location changes between runs (`--models-dir` or the data folder moved),
   the old behaviour downloaded into the new location while this keeps the recorded one. It matches
   the house pattern (DeepSeek saguaro.py:9054, MiniMax saguaro.py:10162) and the report lists the
   no-flags re-setup as manager GPU item 2, but strictly it is a behaviour change outside
   `--model-dir`; fine to keep, worth a word in the report.
3. **choose_family now scans every --model-dir folder** (saguaro.py:3096): for the common
   DeepSeek-folder case the cost is stats only, but if a stray file's size happens to complete a
   quant's every published size, the content pass hashes whole files (the 21.8 GB shape) with
   "reading ..." lines during family selection. The all-sizes-present prefilter (saguaro.py:11818)
   makes this unlikely and the report's GPU item 6 covers confirming it on real files; a cheaper
   guard would be to run the content pass only once the family is already qwen4.
4. **The scan re-reads the catalog per model** - `Q4F.models()` inside the comprehension
   (saguaro.py:11799-11800) parses tools/qwen4/models.json once per released model (plus once per
   `released()`); trivial today (one released model), one `cat = Q4F.models()` would do.
5. **The name pass trusts name + exact size, not sha256** (saguaro.py:11806): a corrupt file under
   a published name is used in place and only caught later by `qwen4_engine_path`
   (saguaro.py:12467). This matches the plan's wording ("by name or by size+sha") and the existing
   `--gguf-dir` path, which also checks name + size only (saguaro.py:12019); noted so the
   asymmetry with `--import-model`'s sha matching is a known choice.
6. **Test gaps** (all minor, the plan's core is covered): no case for a folder with two quant sets
   (nit 1), no assertion on the "reading ..." line, and no end-to-end `set_up_qwen4` run with
   `--model-dir` (the manager's GPU list covers the real shapes).

## GPU tests left to the manager

None new beyond the report's §6 list (its own command end to end, the no-flags re-setup, the
content pass on real renamed shards, the Mac path, AMD/HIP, the stray-size-matching folder) - all
correctly withheld from this run; nothing in the diff needs a card to review.