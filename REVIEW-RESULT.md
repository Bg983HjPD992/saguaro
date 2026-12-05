# REVIEW-RESULT - i8-kld-qwen4-arm

**Verdict: MERGE-WITH-NITS** - no correctness bugs found; every claim in REPORT-i8-kld-qwen4-arm.md re-verified
against the tree (citations, source behaviour, test results, dry runs); the nits below are polish / already
disclosed in the report. Reviewed `git diff 43e74dacfd1219a81cd25ef7a83c954af942b057..HEAD` (4 files:
tools/accuracy/vs_llamacpp.py, tools/accuracy/test_vs_llamacpp.py, docs/SETTINGS.md, the REPORT) against
PLAN-i8-kld-qwen4-arm.md. No GPU touched; no code edited.

## The brief's checks, with file:line

**Correctness.** The arm table (vs_llamacpp.py:152-166) matches the engine source and docs exactly:
`--kv fp16` is a real parser flag (engines/qfn/src/program/generate.cpp:3076, `else if (a == "--kv") o.kv =
next("--kv")` - re-read per occurrence, so the arm's trailing copy beats the config's `--kv int8` that
saguaro.py:10240 writes); `SAGUARO_HC_Q8` is read at engines/qfn/src/core/native_dense.cpp:54 with the BF16
rounding note (max |err| 0.0078 on UD-Q4_K_XL) at :58; `SAGUARO_AB_Q8` at native_dense.cpp:426 with the
`ssm_beta_alpha` + `blk.1.ple_value` names at :427. Docs cites accurate: docs/SETTINGS.md:2347 (`--kv` row),
:2498 (`SAGUARO_HC_Q8`), :2499 (`SAGUARO_AB_Q8`). The guard (vs_llamacpp.py:717-735) is fail-closed and its
exe test matches the setup's own binary naming (saguaro.py:897-899, `qfn_qwen4_exe()` =
`<build>/qfn-qwen4/saguaro-qfn-qwen4[.exe]`; the compiled-path config at saguaro.py:10225 carries `--pack` /
`--native`). kl.py interactions verified: `--expert-profile-save` dropped by DROP_VALUE (tools/qfn/kl.py:20),
FIXED_ENV (kl.py:21) does NOT contain SAGUARO_HC_Q8/SAGUARO_AB_Q8 so the arms' env survives to the engine
(kl.py:198-201 applies cfg env then FIXED_ENV then a.env), arm args append after FIXED via `engine_cmd(...) +
a.arg` (kl.py:178) - all confirmed in my own dry runs below. The 248045/248046 carry-over claims check out
(kl.py:14; tools/qwen4/batch_bisect.py:103; tools/qwen4/mtp_speed.py:46).

**Feature OFF unchanged.** `check_arch_cfg` returns immediately for any other arch (vs_llamacpp.py:723-724);
the new `ARMS["qwen4"]` key is inert for other archs (`arms_for` indexes only the requested arch,
vs_llamacpp.py:700-711); both call sites pass through for `--arch qfn` (my dry run: the Flash-Next-shaped
config runs rc 0 under `--arch qwen4`-less `--arch qfn`). The only other diffs are the module docstring
(vs_llamacpp.py:41-48), the two `--arch` helps (:999-1000, :1026) and the SETTINGS.md note - the help changes
are what the plan asked for ("document it in the tool's help and docs"). `main()`'s description reads only
docstring line 1 (:956), unchanged. No serve/qfn_engine.py or engine file in the diff (generated-file rule
vacuously satisfied).

**Locks / threads / stdout.** N/A to this change: single-threaded tooling code, no new locks, no new threads;
kl.py's stdout reader thread (kl.py:213) is untouched and the dry runs never reach it.

**Tests that really exercise the change.** `Qwen4Arms` (tools/accuracy/test_vs_llamacpp.py:302-340) pins the
table's exact args/env, the citation regex in every `why`, `arms_for` selection, and the guard's accept
(compiled-path, `.exe`) / ignore (other arch) / refuse (Flash-Next, 1.2.x runtime-path, hand-written) cases
with the missing thing named. I did not run the module (run restriction: only the plan-named modules; it is
not `tools/test_setup_*.py`) - verified by inspection instead: 31 `def test_` now vs 29 at the base (`git
show 43e74dac:tools/accuracy/test_vs_llamacpp.py`), matching the report's "31 OK (29 + 2)"; CPU-only; its
SCRATCH is `<repo>/scratch/test_vs_llamacpp` (test_vs_llamacpp.py:36), in-repo. The guard's two call sites
(cmd_run :785, cmd_attribution :920) are not unit-tested end-to-end, but I exercised both myself (below).

**No paths outside the repo, no secrets.** New code carries no absolute path (QWEN4_EXE is a bare name,
vs_llamacpp.py:714); the test's fixture paths (`/b/...`, `/m/...`) are strings the guard only parses, never
stats, and the fixtures are written under in-repo `scratch/` (gitignored, .gitignore:22). No credentials
anywhere in the diff. (The pre-existing `LLAMA_BIN` default at vs_llamacpp.py:85 is not from this change.)

## What I ran (CPU only, one module at a time)

The plan's `tools/test_setup_*.py`, each `python -m unittest tools.test_setup_<m>` - all 16, results match
the report exactly: amd 37 OK, buildlog 6 OK, dash 45 ran / 3 failures, download 2 OK, ds4 83 OK, hy4 35 OK,
ik2 69 OK, intel 14 OK, ling 37 OK, memlock 9 OK, mm3 31 OK, qfn 169 OK (1 skipped), qwen4 97 OK,
server_settings 6 OK, tui 25 OK, vswhere 10 OK.

The dash 3 (braille goldens) are pre-existing as claimed: 9a3630eb9 is an ancestor of the base
(`git merge-base --is-ancestor`), and the branch diff touches no dash/graphs/goldens file. The
test_settings_doc error claim likewise checks out by inspection: engines/qfn/src/qwen35/q36_engine.cu does
not exist (d9fb15b53, also an ancestor of the base) while tools/test_settings_doc.py:113 still scans it.
One observation: in a first dash run a 4th failure appeared (`test_only_maya_s_..._starting_maya_before_it_
runs`, a timing-dependent startup assert) that did not reproduce on rerun - a flake, unrelated to this
branch (no dash file in the diff), but the module has more than the 3 deterministic failures the report lists.

My own dry run of the argument plumbing (the plan's "one short CPU-only dry run"), fixtures and outputs
under `scratch/review-dryrun/` (gitignored), all with `/opt/llm/saguaro/.venv/bin/python`:

- base `run --arch qwen4 --dry-run` (rc 0): `saguaro-qfn-qwen4 --serve --pack ... --native ...` + the
  config's args (with `--expert-profile-save` dropped by kl.py's DROP_VALUE) + FIXED + `--short-read 1032`;
  env carries SAGUARO_LOGPOS / SAGUARO_LOGPOS_TOPK=64 / SAGUARO_DUMP_FIRST_LOGITS - the qfn arm's same dump.
- `attribution --arch qwen4 --dry-run` (rc 0): all three arms print - `kv-fp16` with `--kv fp16` trailing
  the command (after the config's `--kv int8`; last copy wins in the parser), `hc-q8-off` / `ab-q8-off` with
  `SAGUARO_HC_Q8=0` / `SAGUARO_AB_Q8=0` in the printed env - plus the compare hint.
- guard: Flash-Next config under `--arch qwen4` refused (rc 1, "exe saguaro-qfn is not saguaro-qfn-qwen4");
  1.2.x runtime-path config refused (exe + "args carry no --pack"); hand-written config refused (no --pack
  / --native); the same Flash-Next config under `--arch qfn` runs (rc 0); `--arm qsa-dense` under qwen4
  refused listing the three qwen4 arms.

## GPU runs for the manager (none done here - confirmed from the report, nothing to add)

1. `vs_llamacpp.py build --out <set>` with `QFN_TOKENIZER` at the Qwen4 pack's tokenizer (CPU; the ids' source).
2. `ref --exec ...` (a card): the llama-perplexity Q8_0 reference logits from the SAME GGUF the engine reads.
3. `run --arch qwen4 --config <the setup's saguaro-qwen4-*.json>` (base) and `attribution --arch qwen4 ...`
   (the three arms; the engine loads per arm, like kl.py).
4. `compare --set <set> --ref <ref> <run dirs>` (CPU): the KLD / same-top / NLL / bucket table.

## Findings by severity

**High / Medium / Low:** none.

**Nits (non-blocking):**

1. tools/accuracy/vs_llamacpp.py:725 - `check_arch_cfg` reads the config unguarded: a missing or malformed
   config under `--arch qwen4` raises a raw FileNotFoundError / JSONDecodeError traceback instead of the
   clean SystemExit the guard itself raises for wrong configs. Not a regression (run_arm:745 read it the
   same way before), but the guard is now the file's first consumer, so a try/except around the read would
   make the refusal consistent.
2. tools/accuracy/vs_llamacpp.py:731-732 - the flag test is token membership in `args`; a pathological
   config could hide `--pack` as another flag's value. Disclosed in the report as accepted for the setup's
   own configs; fine as scoped.
3. docs/SETTINGS.md:2502 - the new note sits under the section titled "Qwen4-35B-A3B (runtime engine)"
   (:2482) whose prose still describes the removed q36 driver, and the table carries the duplicate
   `SAGUARO_GEO_QWEN4` rows (:2497 / :2500) - all pre-existing and disclosed in the report as out-of-plan
   scope; the note's own placement (after the path-B Build-switch table it measures) is correct.

**Observation:** the flaky 4th dash failure above (timing, not this branch) - worth an owner look someday.

## Commit hygiene

Three commits, one per step, each adding only its intended files (7793f0333: the two tool files;
49e2a6979: docs/SETTINGS.md; 6d2f8690d: the REPORT, force-added past the ambient exclude as its message
says). No attribution lines; working tree clean; diff is 4 files, +219/-4.