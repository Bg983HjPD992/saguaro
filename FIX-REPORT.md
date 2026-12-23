# FIX-REPORT - the REVIEW-RESULT findings, fixed

Reviewed REVIEW-RESULT.md (verdict FIX-FIRST, 2 findings) against this branch; both findings fixed and
committed as one (the review's own instruction: fold the nit into the finding-1 fix), commit 769ea28e68.
No BLOCKED.md: every finding was coder-side and done here. CPU only; no GPU, no engine, no nvidia-smi, no
download; the HIP syntax check (CPU-side compile check) run clean; the manager's GPU card install test is
listed below, not run.

## Finding 1 (HIGH) - the nano/ud_q4_k_xl pack's download URL was missing its Hugging Face subfolder: FIXED

What changed (tools/nemochonk/setup.py, NC.entry(), the hy4_entry pattern the review named):

- The entry dict now carries `"source_folders": {}`, and each file records `m["source_folders"][e["name"]] =
  (e.get("folder") or "").strip("/")` alongside `m["sources"]`. saguaro.py file_url (saguaro.py:5657-5662)
  takes a file's folder from `source_folders` when the name is in `sources`, so the download URL for the two
  ud_q4_k_xl shards is now `.../resolve/<rev>/UD-Q4_K_XL/NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-0000N-of-00002.gguf`
  - the same URL the suite's NC.url test always asserted - instead of the top-level path that 404s.
- The entry docstring records the new key. Nothing else in the download path moved: offer_download still
  writes to `d/<name>` via curl -o / S.download (the local destination stays flat), so the written config's
  "pack" path and nemochonk_dir's existing-folder check are unchanged, exactly as the review's fix note said.
- Blast radius confirmed as the review stated: the other five NemoChonk packs have every file folder ""
  (source_folders[name] = "" = the top, unchanged), and all of Muse Glimmer is unaffected - tools/glimmer/
  models.json carries no folder at all (every file top-level; the subfolder files are import-only, matched by
  size+sha256, never downloaded). GL.entry/entry_default were left alone on purpose: the defect and its fix
  are NemoChonk's, and adding a no-op key to Glimmer's entries would change nothing but its shape.

Test added (the review's ask, mirroring test_the_url_is_the_pinned_revision):
tools/test_setup_nemochonk.py, TestShaPinning.test_the_entry_url_carries_the_folder - NC.entry("nano",
"ud_q4_k_xl") through saguaro.py file_url: both shards at /resolve/<rev>/UD-Q4_K_XL/..., the mmproj from the
primary repo at the top, and the flat mxfp4 entry's URL unchanged. This closes the exact test gap the review
named (the suite exercised NC.url but never the entry->file_url download URL).

## Finding 2 (LOW, nit) - missing trailing newlines: FIXED

families/nemochonk.py, families/glimmer.py, tools/test_setup_nemochonk.py and tools/test_setup_glimmer.py
each got their trailing newline (the review: "cosmetic; fold into the finding-1 fix" - folded in, same commit).

## No other findings to act on

REVIEW-RESULT.md raises nothing else: the "brief's other checks" section is all clean (feature-off behaviour,
locks/threads, generated file untouched, no weakened assertions, no outside paths or secrets, no rules
touched), and the plan-conformance table has no outstanding item - item 3's defect was finding 1, now fixed.

## Tests run (CPU only; the changed files' modules, one at a time, on /opt/llm/saguaro/.venv/bin/python)

Per the plan's binding manager note (12-22 21:40): only the changed files' tests, not the whole tools suite.

- tools.test_setup_nemochonk 30 OK (was 29; +1 the new folder-URL test)
- tools.test_setup_glimmer 30 OK
- tools.test_family_descriptors 20 OK (the two families' descriptor files were touched for the newline nit)

The other plan-named modules (test_maya_quants, test_cfg7_completeness, test_models_doc, test_setup_qfn) were
not re-run: this fix changes no file they cover (tools/nemochonk/setup.py, its test, the two family
descriptors, the glimmer test). The whole tools suite remains the manager's at the merge.

## HIP syntax check - run, clean (never deferred)

python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
/data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16: app 2 of 2, engines/qfn 264 of 264, ggml 56 of
56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 -
646/646 HIP compiles clean for gfx1201, EXIT:0 (log: scratch/hip_syntax_fix.log). The fix touches no compiled
code (Python + tests only), so this confirms no regression; the earlier coder run (scratch/hip_syntax.log,
646/646) still stands as the branch's evidence.

## GPU tests left to the manager (listed, not run - no GPU here; the cards serve other work)

The manager's card install test, REPORT-setup-nc-gl-offer.md section 3, unchanged except that its CAUTION is
now resolved - finding 1 is fixed, so the nano ud_q4_k_xl pack downloads:

1. The setup on a cc 6.1+ CUDA (Tesla P40 / GTX 10 class) or gfx1201 ROCm card with network, for both
   families: the model list shows "NemoChonk" and "Muse Glimmer 1.5 30B".
2. The gated downloads: nano mxfp4 58.7 / q2_k 49.6 / ud_q4_k_xl 58.7 (this is the one finding 1 broke - it
   must now succeed from the UD-Q4_K_XL subfolder) / ud_iq2_xxs 32.1; flash mxfp4 244.6 / q2_k 203.4;
   Glimmer's Q4_K pack 19.23 GB.
3. The licence files next to the model: LICENSE.mistral5 (NemoChonk); LICENSE + USAGE_POLICY.md (Glimmer).
4. The configs written: saguaro-nemochonk-<geometry>.json, saguaro-muse-glimmer-1.5-30b.json.
5. --import-model by size+sha256 for both families.
6. setup_plan_check remains a spoken skip on this branch until the host's --plan verdict format lands
   (GL1.1/N1.1); re-run the plan check once it does.
7. The whole tools suite at the merge (the plan's binding manager note).

## Commits

- 769ea28e68 - finding 1's fix (NC.entry's source_folders) + the new folder-URL test + nit 2's four trailing
  newlines, per the review's fold-in note. (This report committed after.)

serve/qfn_engine.py untouched; no sub-agents; worktree-contained (relative paths only, scratch/ for the log).