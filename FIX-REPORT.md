# FIX-REPORT - the REVIEW-RESULT findings, fixed and recorded

Reviewed REVIEW-RESULT.md (verdict FIX-FIRST: one correctness bug the coder can fix, six nits, observations
left as observations) against this branch. The FIX-FIRST is fixed, nits 2-6 are fixed, nit 7 is deliberately
not changed (it waits on the manager's REPORT §7.3 answer - the review's own framing), each as its own commit
on top of 4e9ae0a15c. No BLOCKED.md: nothing needed a manager action, a missing tool or a scope decision.
CPU only throughout: no GPU, no engine, no nvidia-smi, no download; the HIP syntax check and the CUDA build
are compiles and do not run the engine; the eleven card checks are listed below for the manager, not run.
Relative paths only (the toolchains' absolute paths are the HIP/CUDA checks' own arguments); serve/qfn_engine.py
untouched; the worktree untouched outside - nothing read, listed or written outside it.

## Finding 1 (FIX-FIRST) - the geometry hold is a dead end when the user names Nano and the setup before is Flash: FIXED

Commit 12f6a0c25c. saguaro.py choose_nemochonk_geometry (the review's saguaro.py:16070-16094).

What was wrong: the loop `for want in (geo, before)` failed on either value whenever it was a known geometry
the catalog does not offer - including the stale installer record `nemochonk_geometry: "flash"` - even when
`--model nemochonk-nano` had named an offered geometry. The refusal's own guidance ("set up NemoChonk Nano
instead: ./saguaro.sh --setup --model nemochonk-nano") was then the command that just failed, because the
stale record is still in the config. Reproduced here before the fix: geo "nano" + prev installer flash ->
SystemExit. Any PC that set up Flash on a 1.4.0-beta build carrying the old offer (the base branch offered
both geometries - Q10 revised) could no longer set up NemoChonk at all: plain --setup stops (the plan's row 5
"or a setup before of it ... stops") and the pointed-at Nano command stopped too.

What changed (inside the function, as the review said): `geo` is resolved first and returned when offered -
an explicitly named offered geometry wins over the stale record; `geo` is refused only when it is a known
geometry the catalog does not offer (`--model nemochonk-flash` says so and stops, the plan's row 5); `before`
is returned when offered and refused only when nothing offered was named. The stop remains for when Flash
would be the effective pick. The docstring carries the rule and why (the refusal must not point at the
command that failed).

Verified after the fix: the reproduced case returns "nano"; flash via --model, a bare setup before of flash,
and flash named over a before of nano all still stop with the refusal naming the working nano command;
plain / named / before nano -> nano; nothing is asked (one geometry offered). The smoke (scratch/smoke_menu.py)
passes unchanged. The case the smoke did not cover - exactly this one - is now locked in by the committed test
module (nit 2 below): TestGeometryHold.test_the_geometry_named_wins_over_a_stale_record.

## Nit 2 - the menu choosers had no committed test coverage: FIXED

Commit f54aabed8c. New tools/test_setup_menus.py - the scratch smoke (gitignored, the review verified)
committed as a test module, the house way (unittest, the module's run line in its docstring, sys.path like
its neighbours): the geometry hold (choose_nemochonk_geometry - the plan's stops, the FIX-FIRST case, the
unknown-name fall-through, nothing asked with one geometry offered), both pack menus over the shared
_menu_screen (first screens, "more published files" drill-down, the fit warn + confirm y and n, the
setup before's pack as the default, the rows' sizes with the MTP head's / DFlash-2 drafter's beside them and
the fit line) and both about lines. choose/ask/warn/fail are recorded fakes; mem_gb is patched to a 40 GiB
machine per test - no env leak into the rest of the suite (the smoke set SAGUARO_SIM_RAM_GB process-wide; a
committed module must not). 17 tests OK; the module joins the tools suite by run_tests.py's discovery
(pattern test_*.py). The smoke itself still passes. This is the gap the review named: the bug lived in the
interactive layer, which the committed modules did not exercise.

## Nit 3 - a direct-constants test was dropped in the GL test rewrite: FIXED

Commit 8c5df5c11b. test_the_engine_is_named_and_is_the_planner restored to tools/test_setup_glimmer.py's
TestFit - its tip's place - verbatim on its subjects (GL.ENGINE == {"target": "saguaro-model",
"exe": "saguaro-model", "planner": True}, GL.FAMILY "glimmer", GL.NAME "Muse-Glimmer-1.5-30B"; the setup
module carries the constants, tools/glimmer/setup.py:40-42), with a comment saying why it is back. The review
called it not a substantive weakening (the subjects were still asserted through the config and fit()'s
planner flag) and offered "a line in the commit message or a restore" - restored, which is the stronger of
the two. tools.test_setup_glimmer 34 OK (33 + 1).

## Nit 4 - stale docstring in NC.entry(): FIXED

Commit e8cd25803e. tools/nemochonk/setup.py entry()'s docstring said "the UD-Q4_K_XL pack's shards live under
a subfolder"; UD-Q4_K_XL left the packs on 12-22 (the menu moved it to "others") and the foldered pack is
ud_q8_k_xl - verified in the catalog (its two shards' "folder": "UD-Q8_K_XL"). The docstring now names the
menu's foldered pack. tools.test_setup_nemochonk 32 OK.

## Nit 5 - stale comment in model_option: FIXED

Commit b7ecfe3bd9. saguaro.py's model_option still described Glimmer as "the Q5 default pack on every host -
one offer, no quant flag"; the menu asks the pack now (set_up_glimmer -> choose_glimmer_pack, the per-host
extras gone). The comment says the 12-22 menu asks the pack at the setup, no quant flag. Checked: no test
asserts the old text.

## Nit 6 - the pinned() docstring's doubled "size": FIXED

Commit e6b80a8cd7. tools/glimmer/setup.py pinned() read "(name, size, size or sha256 null)"; folded to
"(name, size or sha256 null)" - the phrasing tools/nemochonk/setup.py's twin pinned() already carries
(checked: the two now read the same). tools.test_setup_glimmer 34 OK.

## Nit 7 - families/glimmer.py's VISION note: NOT CHANGED - deliberately, it waits on REPORT §7.3

The review's own framing: "One line to align, whenever the manager answers §7.3." REPORT §7.3 is an open
question for the manager - the text-only scope extension beyond the plan's letter, with "if the manager wants
Glimmer's tower described as offered, it is one paragraph back." Changing the VISION note now takes a side in
that open question (the note either describes the tower as served or says not in this release, as
families/nemochonk.py's does), and the review verified the note is descriptor metadata nothing reads - no
contradiction is user-facing, and the plan names only nemochonk_about() and the pages, both already done.
Left as written; the one-line alignment belongs with the §7.3 answer, whoever gives it.

One related observation for that same answer (not a review finding; left as is for the same reason):
families/glimmer.py's QUANTS["keys"] comment still says "one default pack on every host - Q5; the Q8_0 pack
is mangonel's extra" - the per-host extra is gone since 296a913ea4 (the menu is the same on every PC), the
same staleness class as nit 5. Aligning the whole glimmer descriptor in one pass with §7.3 keeps the two
family descriptors consistent by decision rather than by drift.

## Checks run (this round; CPU only - the two builds compile and do not run the engine)

- Finding 1 reproduced on the pre-fix tree (geo nano + prev installer flash -> SystemExit, the refusal's
  guidance naming the command that failed), then re-run after the fix: the fixed case, the plan's stops and
  the about/menu paths all behave (above); scratch/smoke_menu.py passes unchanged before and after.
- Test modules, one at a time (the diff's own modules; the venv python): tools.test_setup_menus 17 OK (new,
  nit 2); tools.test_setup_nemochonk 32 OK (after nit 4); tools.test_setup_glimmer 34 OK (after nits 3 and
  6). The branch's other modules (maya_quants, family_descriptors, cfg7_completeness, the docs and attribution
  modules) are untouched by this round's diff - the review re-ran them clean over the same catalogs; the whole
  suite stays the manager's per the 12-22 21:40 note.
- HIP syntax check (the manager's command, never deferred): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> clean, 646/646 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192, tests 75,
  tools 2), EXIT:0. Log: scratch/fix-hip-check.log. Matches the review's run exactly. This round's diff
  touches no C++ (the review verified the same of the branch), so the check is a sanity re-run, as there.
- CUDA build (the review's command, same pinned llama.cpp 3cf03257, same toolkit): `python3 tools/build.py
  scratch/build-fix-cuda --nvcc /usr/local/cuda-13.1/bin/nvcc --llama-dir
  /data/llm/toolchains/llama.cpp-3cf03257` -> sm_75, 252 files, EXIT:0, engine binary built
  (scratch/build-fix-cuda/qfn/saguaro-qfn, 117 MB). Log: scratch/fix-cuda-build.log. Sanity only - the diff
  is Python; nothing here runs the binary.

## GPU tests left to the manager (never run here - the cards serve other work)

The eleven card checks owed (REVIEW-RESULT "GPU tests left to the manager"; the branch REPORT §5 - each
offered file: one load + one answer, on a cc 6.1+ CUDA or gfx1201 ROCm card, plus the drafter's acceptance on
the load for Glimmer's packs):

- NemoChonk Nano: MXFP4 (ggml-org, 53.4 GB), Q2_K (ggml-org, 44.2), UD-Q2_K_XL (unsloth, 38.3), UD-Q3_K_XL
  (unsloth, 49.9), UD-Q8_K_XL (unsloth, 58.0, two shards under UD-Q8_K_XL/ - the foldered download path is
  covered by tools/test_setup_nemochonk.py's test_the_entry_url_carries_the_folder; the load is the check).
- Muse Glimmer: INT4 Q4_K (meta-models, 15.69 + 1.88), Q4_K_M (ggml-org, 19.25 + 2.96), UD-Q5_K_M (unsloth,
  19.19 + 2.96 - the drafter from unsloth's dflash/ subfolder), UD-Q5_K_XL (unsloth, 21.78 + 2.96), UD-Q6_K_XL
  (unsloth, 26.25 + 2.96), Q8_0 (ggml-org, 29.61 + 2.96).

The UD-Q3_K_XL load also settles REPORT §7.1 (its tensor types: if the file carries Q3_K tensors, it belongs
in held_types until nc-gl-quant-types merges). And with the card round, REPORT §7.2 (the drafter pairing) and
§7.3 (the text-only scope - which would then carry nit 7's one-line VISION alignment and the QUANTS comment
above) come due as well.