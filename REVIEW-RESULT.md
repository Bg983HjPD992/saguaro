# REVIEW-RESULT - ds4-1214-xs2-default

MERGE-WITH-NITS

Reviewed `git diff aaf9e5805a68cb598fca0620db7a5a79ad56b708..HEAD` (4 commits: `f78e85d35b` the setup's xs2
default, `04c8d2d095` the engine's draft keys + the arms tool, `3fe8d7ed0c` the tests, `65af648721` the REPORT)
read-only against PLAN-ds4-1214-xs2-default.md and REPORT-ds4-1214-xs2-default.md. Nine files, +1328/-35;
`serve/qfn_engine.py`, `engines/`, `include/` untouched (`git diff --name-only` confirmed). No GPU, no engine,
no network; the four named test modules re-run one at a time CPU-only with TMPDIR=scratch: `tools.test_setup_ds4`
141 OK, `tools.test_ds4_draft_keys` 4 OK, `tools/card_tests/test_dspark1214_arms.py` 21 OK,
`tools.test_settings_doc` 5 OK - the report's counts exactly.

## FINDINGS

### NIT-1 - the arms tool's own docstring contradicts itself about --draft-env

`tools/card_tests/dspark1214_arms.py:40-41` still says the `off` arm runs "for the loaded-but-idle footprint the
arm's --draft-env figures show" - carried over verbatim from the restored cal-branch tip, where --draft-env rode
BOTH arms. With the plan's change (`arm_env`, `tools/card_tests/dspark1214_arms.py:214-226`, applied at :236) the
keys go to the `on` arm alone, so the `off` arm's figures no longer reflect --draft-env; the very next paragraph
(:43-45) states the new rule correctly. A sentence to drop or reword at merge; no behaviour at stake.

### NIT-2 - the arms tool's docstring names a file this tree does not have

`tools/card_tests/dspark1214_arms.py:48` points at `tools/ds4/drafter_vram.py`, which lives only on the unmerged
sibling branch `saguaro/q1-ds4-dspark-1214-cal` (commit `b2211a408a`; `ls tools/ds4/` has no such file here).
Disclosed in REPORT §7 ("resolve at merge"); the tool works without it - the reference is a pointer. Restated so
the merge does not drop it silently.

### NIT-3 - the xs2 placement hardcodes what the download reads from the manifest

`saguaro.py:8528-8530` places `dspark-xs2.bin` / `dspark-xs2.json` by hardcoded names, while the download list
(`saguaro.py:8524`, `want`) derives from the manifest's file keys. A manifest rename would download the new names
and then skip placement, failing on the generic "the xs2 drafter did not land as dspark.bin" (`saguaro.py:8532`).
The names are pinned by `tools/test_setup_ds4.py`'s `test_the_manifest_pins_the_xs2_pair`, so the drift cannot
reach a run unnoticed - a consistency nit, not a live path.

### NIT-4 - REPORT §4/§7 overstate what a re-setup does to an existing install

`REPORT-ds4-1214-xs2-default.md:117` ("a re-setup on the class host rewrites the config to on + keys") and the
matching §7 sentence hold only for a config before that carries NO `--dspark`: an existing 1214 install's config
was written by the old setup with `--dspark none`, and `keep_args` (`saguaro.py:5993`, keep-list at `saguaro.py:9494`)
keeps it - the class rule deliberately does not overwrite (pinned by `test_a_config_before_saying_none_keeps_its_none`,
`saguaro.py:9516-9518`), and the drafting question is asked again as always (`saguaro.py:9744-9748`). The
migration to on + keys happens for configs without a `--dspark` (the bullet's own last clause, "a kept
`--dspark none` ... honoured as always", is the accurate half). A manager expecting old installs to migrate on
re-setup should read §7's last question ("whether old installs should be migrated is the manager's call") as the
operative sentence. Wording, not code.

## VERIFIED (the report's claims, checked against the tree, not taken on word)

- **The engine fix** (`src/ds4/ds4_model.cu`): both no-blocks branches sit before any parsing - `draft_devs`
  :8755-8760 (before `const Group& G = groups[...`), `draft_caps` :8811-8815 (before `std::vector<long> n;`) -
  one stderr line each ("ignored: no drafter (no DSpark blocks loaded)", :8759/:8814) and `return true`; the old
  load failure string is gone from both. The vectors stay empty and every reader guards empty: `vram_cap` :8800
  (`l.mtp && !draft_vram.empty()`), :9598, :10906 (`!draft_dev.empty() || !draft_gpu.empty()`), the apply loop
  :5153. The real errors survive: malformed list, count neither 1 nor the blocks', cap past a block's experts,
  mixed-precision block under a cap (`draft_caps` :8838-8852); the `ok = ok && (n.size() == 1 || ...)` rewrite
  :8832 is equivalent given the no-blocks return above it. `SAGUARO_DS4_DRAFT_GPU` still fails without blocks
  (:8738) - not the plan's key, disclosed and pinned. Unset-key paths return early as before (:8754/:8813), so
  the feature-OFF engine path is byte-identical. The call sites are unconditional on `n_mtp` (:5152/:8946), so
  the new branch is the reachable one with `--dspark none`.
- **The class rule** (`saguaro.py`): `ds4_1214_draft_class` :9419-9424 - four or more cards, every one in
  `qfn_fit.t4_sized`'s [14.0, 17.0) GB band (`tools/qfn_fit.py:99,411-413`; a T4's 15.0 in, an 80 GB card out -
  checked live), non-hip. `write_config_ds4` :9516-9518 writes `--dspark on` only for 1214 on the class with
  `--drafting` not off; the keys ride their own `merge_env` layer :9554-9556 between the tuning and the
  config-before layers, so a config-before or `--env` value wins (`merge_env` :5677-5690, later layers win;
  `ds4_ram_env` :9253 carries the old env). The `installer.speed_calibration` record :9597-9601 suppresses
  `needs_speed_calibration` (`saguaro.py:6476` - `"speed_calibration" not in installer`), so a start does not
  measure; `saved_calibration` :6164 reads a separate store, untouched. `set_up_ds4`'s `settled` :9744-9748
  skips the question and the calibration only for on + record + no `--drafting`; every other layout keeps
  `--dspark none` and the question as before. 1017 and EXL3 paths are unchanged by construction (the `model ==
  DS4_1214` gates; `ds4_model_for` :9302-9307 yields only DS4/DS4_1214).
- **The `own` change** (`saguaro.py:9715`): for 1214, `dj` was always explicit (:9716-9717) - `own` had no
  effect on the pack there; the change only stops `ds4_alt_drafter()` from being consulted for 1214, which
  removes a latent `fail()` on `SAGUARO_DS4_DRAFTER=dflash` (a 1214 value, not in maya/drafters) and puts the
  unknown-name refusal in `ds4_1214_drafter_step` :8517-8519 instead. For 1017/EXL3 the expression is as before.
- **The xs2 step** (`saguaro.py:8505-8533`): the fast path keeps an existing pair (an earlier dflash conversion
  included - disclosed, REPORT §4/§7); unknown `SAGUARO_DS4_DRAFTER` stops the setup; `dflash` routes to the old
  path verbatim (`ds4_1214_dflash_drafter_step` :8536+, the pre-change body). `ds4_1214_xs2_drafter_model` :8488
  is `offer_download`'s form; the `.json`'s empty sha rides `offer_download`'s `if want and` skip
  (`saguaro.py:5109`); `file_incomplete` :4549 checks the manifest sizes; a crash between download and placement
  is healed on the next run (complete xs2 files skip the download, the placement loop still runs).
- **The manifest** (`tools/ds4/download_gguf.json`): the pins match `ref/xs2-expected.txt` character for character
  (4251725568 / `eaed5796...`, 99146 / empty); MIT credit in the note and `docs/SETTINGS.md:1144-1153`;
  `REVISION-PENDING` as the whole 1214 section's (checked: section, `drafter` and `drafter_xs2` all carry it -
  the manager pins before the first download, REPORT §7).
- **The restored arms tool**: diffed against `saguaro/q1-ds4-dspark-1214-cal:tools/card_tests/dspark1214_arms.py`
  (the reviewed tip) - the only differences are the intended `arm_env` change (docstring :43-45, the function
  :214-226, `run_arm` :236, the `--draft-env` help :322-324) and the step-3 tightening to `KEY=VALUE` entries
  only (:223-225). The engine's new note cannot false-positive the tool's `NO_DRAFTER` sentinel ("no DSpark
  drafter blocks", :82 vs "no drafter (no DSpark blocks loaded)"), nor `CAP_RE`/`SERVE_RE`. `tc["env"] = {}`
  where the config had none is read as absent by the server (`serve/server.py:3660` `cfg.get("env") or {}`).
- **The tests exercise the change**: `Draft1214Class` (12 tests) drives the real `write_config_ds4` against a
  real pack fixture (`tensors.txt` decides `has_drafter`) for every layout the plan names; `Drafter1214`'s new
  tests pin the manifest, the default placement (nothing converted, originals placed not left) and the unknown
  name; `tools/test_ds4_draft_keys.py` compiles the two REAL engine methods host-only (`g++ -std=c++17 -Wall
  -Wextra -Werror`, the methods extracted verbatim from the source) and runs both new branches, the preserved
  errors and the note wording, plus three source-shape pins (branch before parsing, old failure gone, DRAFT_GPU
  still refusing). The `ref/cap32.out` / `ref/none.out` figures behind the plan check out (22.0/12.6/6.9 vs
  13.8/10.0/7.3) - and they were run as two invocations, the workaround `arm_env` removes.
- **Locks / threads / stdout**: no new locks, no nested acquire; the setup path is single-threaded; the arms
  tool's `ThreadPoolExecutor` (:261) is HTTP-only with no stdout writes in the threads (the cal branch's own
  pattern); the engine's notes are single `fprintf(stderr, ...)` calls at a single-threaded load.
- **Feature OFF**: 1017/EXL3 configs, the drafter step and `own` are byte-identical paths; the engine's
  unset-key paths return as before; a non-class 1214 host still gets `--dspark none`, no keys, no record; the
  arms tool is new and opt-in. `serve/qfn_engine.py` and the generated files are untouched (no `engines/qfn/`
  change, so no regeneration owed).
- **No paths outside the repo, no secrets**: the tests write under TMPDIR (run with TMPDIR=scratch;
  `tempfile.TemporaryDirectory()` is the repo's own pattern, `tools/test_ds4_prompt_skip.py:130`); the download
  URLs are public Hugging Face ones; no token handling added.
- **Commit hygiene**: four commits, one per plan step plus the REPORT; the per-commit file lists and the
  +141/-20, +580/-11, +432/-6 stats match REPORT §2 exactly; no Co-Authored-By / Claude-Session / Assisted-by
  trailers; working tree clean; PLAN/ref/scratch untracked past the shared exclude as the house way.

## GPU / network owed to the manager (none run here - confirming REPORT §6, nothing to add)

1. The full-tree nvcc build (`src/ds4/ds4_model.cu` changed; the host-only fixture compile is not a CUDA build).
2. The fix on the engine: `--dspark none` with `SAGUARO_DS4_DRAFT_VRAM=32` / `SAGUARO_DS4_DRAFT_DEV=0` exported
   - the two ignored lines and a serving load; with `--dspark on` the caps and members place as before.
3. The xs2 download at a pinned revision (the manifest's `REVISION-PENDING`; the `.json`'s sha256 is
   unpublished - size-pinned, REPORT §7).
4. mangonel: the stock 4x T4 setup's config (on + keys + record, no start measuring) and the 1/2/4-chat figures;
   `tools/card_tests/dspark1214_arms.py --draft-env ...` in ONE invocation grading the xs2 arm against the
   baselines.
5. The opt-in: `SAGUARO_DS4_DRAFTER=dflash --setup` converts as before; an unknown name stops.
6. A non-class layout: the kept `--dspark none` + the drafting question; an old install keeps its drafter.

REVIEW-RESULT.md the only file written and committed (named path, force-added past the shared `info/exclude`
that names it - line 42, the `00c74ebc0d` precedent); no GPU, no engine, no nvidia-smi load, no network; no
sub-agents; relative paths only; no cd, no git stash, no git add -A; the four test modules run one at a time
CPU-only with TMPDIR=scratch.