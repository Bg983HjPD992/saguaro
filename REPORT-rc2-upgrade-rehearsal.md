# REPORT-rc2-upgrade-rehearsal - the stock update from v1.3.13 and from v1.4.0-rc1 to q1-rc2, on scratch installs, no cards

Plan: PLAN-rc2-upgrade-rehearsal.md. Base: saguaro/q1-rc2 at 2ed10d94ad. Target: the q1-rc2 tip as it stood after
the fixes this rehearsal made - 42fe0a74e115f184a08cf598cf28ac4aa9fc1718 (the three fixes + the docs sentence;
the pre-fix target was 2ed10d94ad, the fix A+B target 0aa3bd888e). CPU only: no GPU, no engine, no nvidia-smi, no
download; serve/qfn_engine.py untouched; every run inside the worktree, logs under scratch/.

## How it ran

- Scratch installs (plan step 1): `scratch/up/v1313` - a clone of this repo at v1.3.13, and `scratch/up/rc1` - a
  clone at v1.4.0-rc1, each with a small fake `.venv/bin` (a `python` symlink to the system python; the driver sets
  `SAGUARO_SH=1`, the flag the real second pass carries, so the fake venv's "you ran python3 saguaro.py directly"
  re-exec artifact stays out of the logs). Engine builds and restarts are stubbed the honest way: the install has
  no build stamp, so the update's own "engine not checked (no build stamp ...)" answer stands and no compile is
  ever started (the path tools/test_update_cli.py's test_no_build_stamp_says_not_checked pins); the update never
  starts a server anyway. Everything else - the checkout, the re-exec into the new version's saguaro.py, every
  config migration, the refusal check, the plan-check attempt, the report lines, the exit codes - ran for real via
  `./saguaro.sh --update --ref <commit>`.
- The driver: scratch/up/drive.py - per case: reset the install to the base tag, write the case's configs and
  fake engine files, run update 1, update 2 (the second `--update`), and the way back (`--ref v1.3.13`), recording
  each run's exit code, every line printed, the configs' full contents after, the files that appeared beside them
  (.bak, .update-aside, the blocked note) and the checkout's HEAD. Records: scratch/up/runs/ (final tip),
  scratch/up/runs-fixAB/ (0aa3bd888e), scratch/up/runs-prefix/ (2ed10d94ad, pre-fix - where the defects below were
  found), scratch/up/summary.txt, scratch/up/step4-phase*-final.log, scratch/hip-check.log.
- Each case ran three times per base (update 1, update 2, way back) = 54 update runs per tip; the final tip's
  matrix was checked programmatically: every exit code as expected, every config byte-identical between update 1,
  update 2 and the way back, the settings-conn checkout rolled back on both bases, every other checkout at the
  target after update 1 and at v1.3.13 after the way back.

## The case table (plan step 3's "case | result | fixed in")

| case | result (v1.3.13 base / v1.4.0-rc1 base) | fixed in |
|---|---|---|
| plain Qwen4 | rc 0 both; config untouched (no migration applies); engine "not checked" (stub); 2nd update rc 0, nothing; way back rc 0, config accepted as-is | - |
| speed switches in "env" under the 1.3 names | rc 0 both; SAGUARO_SPEC_PIPE=1 / SAGUARO_SPEC_PIPE_ROWS=8 / SAGUARO_HC_P40=auto -> settings.spec_pipe=true / spec_pipe_rows=8 / hc_p40="auto", one [ok] line each, env emptied, .bak-...-pre-live-config kept; 2nd update rc 0, no line repeated, config unchanged; way back rc 0 | - |
| the P40 ones (old and new names) | rc 0 both; env SAGUARO_P40_EXPERT=1 with settings.p40_expert=true already set: "settings.p40_expert is already set (= true) - the settings value wins; the env entry is dropped"; env SAGUARO_ATTN_P40=0 -> settings.attn_p40=false ([ok]); .bak kept; 2nd update rc 0 nothing; way back rc 0 | - |
| a "settings" block with api_key / allow / host inside it | rc 1 both; refused before anything is built or changed: one warn naming each key, what the server would do without it and where to set it (--allow / top level ...); the checkout goes back (v1.3.13 base: was left on the new ref - fixed; rc1 base: rolled back already); .saguaro-update-blocked.json noted for /health; config untouched; 2nd update refuses the same way; way back rc 0 | 0aa3bd888e (the v1.3.13 base's rollback) |
| a deleted name | rc 0 both; SAGUARO_ALLOWED_HOSTS / SAGUARO_GLM_CPU_PIN dropped, one [!] line each "(no 1.4 setting)", env emptied, .bak kept; 2nd update rc 0 nothing; way back rc 0 | - |
| an unknown key | rc 0 both; the key stays; BEFORE the fix: nothing was printed about it (the report lived inside the "config was rewritten" branch); AFTER: "1 env key(s) kept, reported: SAGUARO_NO_SUCH_SWITCH=7 (no home yet)"; config untouched, no .bak; 2nd update reports the same, changes nothing; way back rc 0 | cbdb4370cb |
| tail skip set on | rc 0 both; SAGUARO_ROUTE_TAIL_SKIP / SAGUARO_GLM_PREFILL_TAIL_SKIP stay (the engines still read them - serve/env_switches.py); BEFORE: silent; AFTER: "2 env key(s) kept, reported: ... (no home yet)" each; way back rc 0 | cbdb4370cb |
| a llama-swap style install with several configs | rc 0 both; --configs-dir swap-configs: three configs processed (the glm one's SAGUARO_SPEC_PIPE / SAGUARO_SM61_DENSE_MMQ moved with one [ok] line each + .bak; the qwen4 one's SAGUARO_OFFLINE=1 dropped with its [!] line + .bak; the ds4 one untouched); "0/3 configs current" + the not-checked list names all three; 2nd update rc 0 nothing; way back rc 0 | - |
| a Mac config | rc 0 both; backend metal: the engine check reads build-metal/ (the stamp path named build-metal in the line); config untouched; 2nd update rc 0 nothing; way back rc 0 | - |

Every line printed was checked against the plan's question - true, clear, and does it say what to do: the move /
already / drop / keep lines name the key, the value and the destination (or the fate); the refusal names each key,
what the server would do without it and where to set it; the "engine not checked" line names the stamp folder and
the command that compiles it (--setup --rebuild); the summary names the count and "the server is not started -
restart it in the supervisor". The one host-noise block in every log is saguaro.sh's memlock warning (this box's
`ulimit -l` hard limit is 8 MiB, under the 8 GiB the smallest pinned tier needs) - real behavior on this host,
not a saguaro finding.

## The way back, and the answer for docs/UPGRADING-1.4.md (plan step 3)

`./saguaro.sh --update --ref v1.3.13` after the update: rc 0 for all nine cases on both bases; the checkout moves
back; every config - migrated or not - is accepted by v1.3.13 as the 1.4 update left it (untouched: v1.3.13's own
migrations do not fire on them). So the old version still starts with the migrated config - with one catch the
rehearsal established and the docs now carry: **1.3.13 never reads the config's "settings" block** (no
settings_schema, no cfg["settings"] read anywhere in the v1.3.13 tree - checked; the "settings" it does read are
the calibration store's, a different namespace), so the switches the update moved there (spec_pipe, p40_expert,
...) are OFF on 1.3.13 - the silent-loss shape of GitHub #34 in reverse. The user has to put the kept
`<config>.bak-<date>-pre-live-config` copy back (or set the old `SAGUARO_*` env names again) to have them there.
For the settings-conn case the config was never migrated (the refusal runs before the migration loop): the user
changes the config (the connection keys to the top level or the flags, as the refusal line says) and updates
again; the blocked note is cleared by the next completed 1.4 update. docs/UPGRADING-1.4.md's "Going back to
1.3.13" said the configs stay and the copy can be put back by hand; it now also says the settings-block switches
are off on 1.3.13 (42fe0a74e1). The page's settings-conn sentence ("Saguaro does not start, and the update stops
before it builds anything") matched the observed behavior exactly.

## Untracked leftovers and the rename (plan step 4)

- The rename ran in the scratch target commit, as the plan says: at the tip,
  `tools/saguaro/rename_folders.py` moved include/maya -> include/saguaro and engines/qfn/{,metal/}include/strata
  -> .../saguaro_qfn, rewrote 1408 files and regenerated the wire codecs; committed in the scratch clone
  (65958628db on the final tip; the earlier round's was c1585ce278). The worktree itself is untouched by it.
- Phase A - stale untracked files in the OLD and in the NEW folder names (the plan's proof): from a v1.3.13
  install with untracked include/maya/core/leftover-old.hpp, include/strata/core/pinned.hpp (the mangonel shape),
  engines/qfn/include/strata/core/leftover-old.hpp, include/saguaro/core/leftover-new.hpp and
  engines/qfn/include/saguaro_qfn/core/leftover-new.hpp, `--update --ref <the rename commit>`: rc 0; the checkout
  crossed the rename; all five went aside (the whole leftover folders where the old tree tracked nothing in them,
  the single files where it did - _aside_unit's rule), one line each naming what moved and where it is kept, all
  five kept byte for byte under .update-aside-2026-12-23/, the tree clean and post-rename after (step4-phaseA-final.log).
- Phase B - the collision the proof needed a fix for: an untracked file under the NEW folder names at a path the
  renamed ref TRACKS (a copy-in deploy's leftover, engines/qfn/include/saguaro_qfn/core/pinned.hpp) stops
  `git checkout` ("would be overwritten by checkout" - and the file list is not among git's last lines, so the
  run showed "could not check out ...: Aborting" and nothing the user could act on), and a re-run stops the same
  way. From v1.3.13 this is unfixable in place (the old code runs the checkout before any new code exists - see
  open questions). On fixed code: checkout_ref now moves those leftovers aside BEFORE the checkout
  (aside_checkout_conflicts, saguaro.py:4500, called at :4563; the move machinery factored out of stale_shadows
  into _aside_moves, :4467, shared): the phase-B rerun on the final tip is rc 0, the leftover kept under
  .update-aside-2026-12-23/, the ref's own header in place (step4-phaseB-final.log). Pinned by
  tools/test_update_cli.py's UpdateAsidesStaleShadows.test_an_untracked_file_the_ref_tracks_moves_aside_before_the_checkout.

## What changed (files)

- saguaro.py - three fixes, one commit each:
  - cbdb4370cb: do_update reports the env keys the migrations KEEP whether or not the config was rewritten
    (:5338-5349: the ren "kept in env" warns and the live "N env key(s) kept, reported" say moved out of the
    rewrite branch - before, a config carrying only kept keys went through --update in silence, against both
    migrations' "kept AND reported" rule; the rehearsal's unknown-key and tail-skip cases).
  - 0aa3bd888e: do_update recovers the ref a pre-1.4 first run moved the checkout from (:5190-5198: when the
    environment carries no SAGUARO_UPDATE_FROM - v1.3.13 records none - and SAGUARO_UPDATE_REEXEC says this IS
    the re-exec'd continuation, the reflog's HEAD@{1} names the ref the update started from), so a refused config
    (or a CTX-8 cancel) puts the checkout back on a v1.3.13 base too - the run's own promise ("the old version
    keeps starting") held on rc1+ bases already and not on v1.3.13.
  - 8cf03ef4ed: checkout_ref's conflict pass (_aside_moves :4467, aside_checkout_conflicts :4500, call :4563) -
    above.
- tools/test_update_cli.py - two tests: the keeps' report (2 keeps, no rewrite, no .bak, idempotent) and the
  checkout collision (the ref's file in place, the leftover kept byte for byte, one line).
- tools/test_settings_refusal_start.py - one test: the refused update of a run that recorded no ref puts the
  checkout back (reflog recovery).
- docs/UPGRADING-1.4.md - 42fe0a74e1: the way-back sentence (above).

## Tests run and their results (one module at a time)

The system python has no jinja2 (pre-existing environment gap; the two serve-importing tests below error without
it): jinja2 was installed into scratch/pylibs (gitignored) and the modules run with PYTHONPATH=scratch/pylibs;
the counts below are with it. Without it: test_update_cli 73 run / 1 env error (ServerStaleWarning's serve
import), test_update_check 10 run / 1 env error (test_health_shows_the_update_block's serve import) - both
errors are the missing module, not the tree.

| module | result |
|---|---|
| tools.test_update_cli | 74 OK |
| tools.test_settings_refusal_start | 9 OK |
| tools.test_update_check | 10 OK |
| tools.test_migrate_renamed_env | 24 OK |
| tools.test_migrate_live_config | 25 OK (4 skipped) |
| HIP syntax check (tools/hip_syntax_check.py --rocm .../rocm-7.1-syntax --ggml .../llama.cpp-3cf03257 --arch gfx1201 -j 16) | rc 0, 646/646 clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192, tests 75, tools 2) - scratch/hip-check.log; the diff is Python-only, this is the never-deferred re-run |

No GPU test binary, no engine, no nvidia-smi, no download; no CUDA build run (the diff touches no GPU code and
the plan stubs the engine builds).

## Left for the manager (GPU / build / release - listed, never run here)

1. A real-engine update on a card-holding host: v1.3.13 and v1.4.0-rc1 installs moved to q1-rc2 with the engines
   really rebuilding (CUDA and HIP) - the stamp verdict, the clean rebuild and the failed-build rollback this
   rehearsal stubbed (no build stamp -> "engine not checked").
2. The CTX-8 plan check with a real engine answering `--plan --settings-file <config> --json` for the migrated
   configs (the rehearsal's fake engines could not answer - the "cannot answer" path ran, the verdict branches
   did not).
3. The rename_folders.py rewrite (1408 files) has been built nowhere: before the rename lands on the branch, a
   full CPU build + the CUDA build + the HIP syntax check of the renamed tree (the rehearsal exercised the update
   mechanics on top of it, not its build).
4. The mangonel regression end to end: a QFN build with a stale untracked include/strata/ present (the
   QfnIncludeOrder test pins the CMake include order; the compile itself is the manager's).
5. The release bump: the target's VERSION still reads 1.4.0-rc1 (q1-rc2 has not bumped) - the update's "VERSION
   ..." line shows the new checkout's VERSION; the bump is the manager's.

## Open questions

1. setup.py's fail() appends "Setup stopped. Fix the item above and run it again - everything already done is
   kept and skipped." to EVERY failure - including --update runs (seen in the pre-fix phase-B log), where
   "Setup stopped" is the wrong word and nothing was set up. Pre-existing at every fail() site; not touched (a
   fail()-wide or signature change reaches every module that imports it - a manager's call).
2. A v1.3.13-base install carrying a colliding untracked leftover (phase B's shape) still trips the OLD code's
   checkout: the old version runs the checkout before any new code exists, so 8cf03ef4ed cannot reach it. The
   user's step: git names the blocking files ("Please move or remove them") - move them aside by hand, then
   update again; the run's own summary shows only "Aborting" (the file list is not among git's last lines). Every
   install already on fixed code - and every install after its first successful update - is covered by the fix.
3. A renamed env key whose value is not the schema's type is reported twice on --update (the ren migration's
   "kept in env: not an integer ..." and the live migration's "kept, reported: ... (no home yet)") - it stays in
   env and the live pass does not know the ren pass kept it. Pre-existing, harmless (the config is untouched);
   left as it is.
4. The .saguaro-update-blocked.json note survives a way back to v1.3.13 (only 1.4+ clears it, on a completed
   update; 1.3.13 does not read it): noted, harmless - the next completed 1.4 update clears it
   (test_a_completed_update_clears_a_stale_block_note pins that).
5. The keeps' report says "(no home yet)" - the fate, not the action ("nothing reads it, you may delete it" vs
   "the engines still read it"). The full reason (tools/migrate_live_config.py's Change.reason) carries more and
   short_reason() truncates it; the migration's contract is "kept AND reported", which the line meets. Left as
   it is - a wording call for the manager if it wants the action in the line.

No BLOCKED.md: nothing required of the coder here was a manager action, a missing tool or a scope decision.

Artifacts: scratch/up/drive.py (the driver), scratch/up/runs{,-fixAB,-prefix}/ (the 54-run matrices per tip),
scratch/up/summary.txt (the runs-fixAB - 0aa3bd888e - matrix's per-case digest), scratch/up/runs/ (the final
matrix's records: 18 case/base JSON, per-case digests), scratch/up/step4-phase{A,B}-final.log,
scratch/hip-check.log; the scratch installs themselves (scratch/up/v1313 - left at v1.3.13, the final matrix's way
back; the driver's per-case reset (`git clean -fdx -e .venv`, scratch/up/drive.py) removed phase B's leftover's
aside folder, and the rename commit 65958628db stays intact in the clone's history - and scratch/up/rc1, also at
v1.3.13) are gitignored and stay for inspection. Nothing was pushed.