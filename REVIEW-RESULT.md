# REVIEW-RESULT - rc136-cardplan (the 1.3.6 card plan + switch_ab.py)

Verdict: **MERGE-WITH-NITS** - the plan's work is in the tree and sound: the run sheet
(docs/design/CARDPLAN-1.3.6.md) and the runner (tools/card_tests/switch_ab.py) carry out
PLAN-rc136-cardplan.md, every load-bearing claim I could re-derive re-derived true (the 59/50
merged/pending counts, the snapshot note, all 30+ load-table branch states, the port_batch
curation exceptions, the int-135 check numbering, the switch names and their start lines, the
cardrun/child_env wiring), and the tool's logic re-verified CPU-only below. One MEDIUM: MG-1's
row misdescribes its branch in two ways and following it verbatim false-FAILs every clean run -
fix that row before the first window. Five LOWs and five NITs, none blocking. GPU untouched:
every card run stays the manager's (the plan's "Left for the manager" + the report's list stand).

## Scope (what the range is, and what this plan's work is)

`git diff b6d39b4..HEAD` is 436 commits / 316 files, but 432 of them are the q1-int-136 base
integration: the plan's base `012ce0bc8` is inside the range, and each of the 109 merges it
carries is recorded "passed review" in INT-136-LIST.md (itself in the range), with its own
REVIEW-RESULT commits riding along (pr-take-4, U90-PREVIEW, A2, PR-eval-2/3, MP1, P124y2, P125a,
P126a, IK3, the P40 audit, PR1225 ...). This plan/report's work is the four commits on the base:
`12b54b259` (CARDPLAN-1.3.6.md, +348), `891993c92` (switch_ab.py +506, the doc's worked example
+22/-7), `0a23acb3a` (the count correction +7/-2), `4c354a456` (this report's sibling, +194) -
three files, +1068 lines, nothing else. The review below is of those; the range-wide checks
(generated files, secrets, outside paths) cover the rest and find nothing new (the base range's
one serve/qfn_engine.py line is `eb4fd4e2e`, the already-merged repeatable-env-nits branch's, and
in this tree serve/qfn_engine.py IS the source - its own header line 3 - with no extractor tool in
the tree, so the generator rule is not engaged by anything here).

## What I re-ran myself (CPU-only; the plan names no test modules, so none was run)

- `python -m py_compile tools/card_tests/switch_ab.py` - rc=0.
- The MG-1 `--dry-run` over the coder's fake config - rc=0, prints the plan, writes NO folder
  (confirmed `scratch/review-rc136/dry-out` does not exist after; the rc135 pre-dry-mkdir lesson holds).
- The error paths: `--off` missing (argparse rc=2), `--off` without `=` (refused by name, rc=1),
  `--exactness kl` with no `--kl-cmd` (the kl-owed NOTE, rc=0), a missing config file (rc=1).
- The coder's scratch assert-script (`scratch/rc136-verify/verify_switch_ab.py`, 139 lines, 40
  asserts over the pure helpers - band edges 2.0 POS / 1.9 NEU / -2.0 NEG in, DIFFERS vs KL-OWED,
  probe_figures' timings>done>wall order, parse_done's last-line rule, update_results'
  header-seed/replace-by-key/headerless behaviour, load_figures' sha fingerprint, write_arm_config's
  env overlay, out_guard, port_guard) - re-run, all passed.
- No GPU of any kind (no CUDA/HIP binary, no engine, no server, no build, no nvidia-smi load).

## Verified (the checks that hold, with the anchors)

**The tool (tools/card_tests/switch_ab.py) - logic and wiring:**
- Every cardrun API it calls exists with the signature used: `family_of` (cardrun.py:82),
  `port_pids` (:312), `ask` (:365), `answer_of` (:378), `model_id` (:409), `read_log`/`log_mark`
  (:425/:435), `CardServer(cfg_path, port, out, python=)` with `.engine_log/.start/.wait_ready/
  .stop/.read_engine_log` (:442-527), `write_test_config -> (path, tc, exe)` (:538), `verdict`
  (:572). The test copy keeps the arm's env block (test_config overlays only SLOT_ENV/STATE_ENV
  keys, cardrun.py:231-241) and drops api_key, so the arm's env reaches the engine.
- The env-overlay chain the docstring claims is real: serve/server.py's `child_env` (server.py:3571)
  copies `os.environ` (:3574) then overlays the config's env block (:3581-3582) - the citation
  server.py:3574-3582 in the docstring (switch_ab.py:20) and the report is exact - so the test
  copy's env block wins over the process env, which is why write_arm_config (switch_ab.py:226-237)
  writes the arm's env there.
- The figures' source: `request_timings` (server.py:8334) emits `prompt_per_second`/
  `predicted_per_second` (:8348/:8351), carried on the reply as `timings` (server.py:8770-8771,
  "llama.cpp's field") - probe_figures' timings-first order (switch_ab.py:154-178) matches.
- The gates: explicit-off required (argparse `required=True` + parse_env_spec refusing a bare name,
  switch_ab.py:192-202, 356-357, 391-392); need-lines checked on the ON arm only (switch_ab.py:452,
  479-480 - the rc135 H1); identity differ -> DIFFERS and FAIL (switch_ab.py:490-492), kl -> the
  row says kl-owed and never fails on a sha (switch_ab.py:100-101, 326-328), report -> no gate;
  speed reported never decided (grade POS/NEU/NEG is the row's, the PASS/FAIL line is the clean-run +
  need-lines + exactness one, switch_ab.py:477-502); the arms interleave off,on per rep
  (switch_ab.py:444-446); the card state sampled around each run (switch_ab.py:259, 290);
  guards: production port 5812 + the config's own port refused (switch_ab.py:207-213), an occupied
  port stops the run (switch_ab.py:435-437), the install-tree --out refused unless --out-inside
  (switch_ab.py:216-223); env restored in the finally (switch_ab.py:458-460); runs.jsonl +
  results.json under --out (switch_ab.py:461-464).
- The pure helpers restate port_batch.py's faithfully - compared against #103's own copy
  (git show saguaro/q1-port-card-batch:tools/card_tests/port_batch.py): update_results'
  header-seed + replace-by-(row-key) + headerless behaviour (:482-500 there), the ROW format and
  ROW_SEP (:468-474 there), delta/grade - switch_ab's copies (switch_ab.py:88-137) read alike.
- Standalone and additive: nothing in the tree imports it (git grep: only the plan and the report
  name it), so the feature-OFF check is vacuous and holds; single-threaded, no locks, stdout is
  line-per-print with flush - the locks/threads/interleaving checks are N/A and hold.

**The run sheet's derivable claims (docs/design/CARDPLAN-1.3.6.md):**
- The counts: 59 merged / 50 pending against `012ce0bc8` reproduced exactly - all 109 INT-136-LIST
  branch tips resolve (0 missing), each tip prefix-matches the list's recorded tip, and
  `git merge-base --is-ancestor saguaro/q1-<task> 012ce0bc8` gives 59/50. The snapshot note holds:
  `5f6690717` exists, 70 of 109 merged into it, and of the 11 that merged after the base the only
  load-table row is MC-1's maya-941-metal (the rest are the port branches - whose status
  port_batch.py collects from the refs - or the two i4 tooling branches).
- Every load-table branch state I checked (30+ rows across MG/MT/PP/MC/P100): all "merged #N"
  branches are ancestors of `012ce0bc8`, all "PENDING #N" are not - including the two post-list
  branches (q1-ple-locked-double-count, q1-glm-mortar-slowload: both pending, neither in the 109)
  and bl37b (ancestor, as PP-4 says). The # numbers match INT-136-LIST (#70 burst-b2, #51
  suffix-drafter, #29 priority-reads, #93 maya-941-metal, #103 port-card-batch, ...).
- The port_batch.py delegation: the tool is NOT in this tree (confirmed), #103's branch exists with
  tip `166a1c6d3`; `NUMERICS_CHANGING` there does NOT list hy4-lend (the flagged gap is real -
  port_batch.py:94-102) while hy4-lend's REPORT (REPORT-port-hy4-lend.md:7, :82-85) and the c136
  changelog draft's line (docs/CHANGELOG-1.3.6-DRAFT.md:38) both say the answers CAN differ;
  glm-hc3-deadlock is curated `{"t4"}` (:116) although its fix is the HIP launch mapping; the
  "13 no-code ports" matches #103's own REPORT ("No-code ports (13 of 38 ...)"). The rc135 drivers
  are described, not copied (they are not in git by design).
- int-135: NOT an ancestor of release/1.3.5 (verified); REPORT-int-135.md's 18-item list exists and
  the plan's "int-135 check N" cites I sampled all match (1 holder, 3 bl37b, 7+8 bl46/bl47 incl.
  the L-b RDNA_IQ=0 rule and the "IQ1_S/IQ2_XXS pass now per H1" wording, 9 bl49, 10 bl5, 11 k4c,
  12 ds4-ep, 13 minp, 14 Mac CI, 15 p100).
- The switches the merged branches add are all in the tree: SAGUARO_BURST_WIDE
  (engines/qfn/include/strata/kernels/verify_kernels.hpp:44), SAGUARO_IK2_LANE_TUNE
  (src/ik2/ik2_main.cu:7155), SAGUARO_GLM_IDLE_PREFETCH (src/core/glm_fast_path.cu:252), the six
  ds4 fusions (src/ds4/ds4_model.cu:4570-4602, ds4_kernels.cu:4335-4343), SAGUARO_GLM_CPU_PIN_1S /
  X3_OVERSUB (glm_fast_path.cu:4303/:3153), the S3 levers (generate.cpp:8089, verify.cpp:3872,
  glm_fast_path.cu:5559), SAGUARO_SM61_Q8IL, SAGUARO_MMQ_DP4A (dp4a_mmq.cu), SAGUARO_DS4_Q6K_MMV
  (ds4_iq.cu:1530), SAGUARO_DS4_EP(+PAIRS), SAGUARO_IK2_RDNA_IQ, SAGUARO_GLM_GIVE_BACK,
  DS4_ELASTIC_CONV. STREAM_STAGE / PRIORITY_READS are absent exactly as their PENDING states say.
- The need-lines the PASS columns name exist: MG-9 "saguaro ds4: DS4_EP on: ..."
  (ds4_model.cu:18063), MG-10/PP-5 "saguaro ds4: Q6_K mmv on (SAGUARO_DS4_Q6K_MMV) ..."
  (ds4_iq.cu:1530), MG-14 "glm fast: ... idle-link expert prefetch on: ...
  (SAGUARO_GLM_IDLE_PREFETCH)" (glm_fast_path.cu:1174-1176), MG-6 "lane size:" (ik2_main.cu:7198),
  MT-6's residency/pcie-balance/lane-info lines, MT-5's "CPU lane 1-socket 1-to-1 pinned"
  (glm_fast_path.cu:4325). (MT-4/MT-5 partially - see LOW-4.)
- MG-2's "no runtime gate": src/spec/suffix_drafter.cpp carries no getenv (0 hits; the engines/qfn
  copy also 0) - verified. PP-4's "attn_rows_on() requires both": ik2_pascal.cu:891-895 requires
  SAGUARO_IK2_ATTN_ROWS AND SAGUARO_IK2_PASCAL_ATTN - verified. MT-1's 6404 MiB reservation line:
  in k4b's own REPORT (:14, :142). MG-9's 12-03 figures: REPORT-ds4-ep-setup.md:4-5. PP-2's KL
  quote: 9944a8562's own message ("NOT bit-identical ... judged with tools/qfn/kl.py"). The tools
  the no-switch loads name all exist (save_restore.py, pause.py, elastic_start.py,
  k4c_glm_start_batch.sh - claims the cards itself (:261), mortar_pressure.sh, p40_sweep.sh -
  identity gate + NOISE arm + the night-1 clock-state lesson, minp_sweep.sh - reads the answer's
  own timings on every backend incl. Metal (:12), p40_gpu_state.py, p100_kl.py - the 1.5x-floor/
  1e-3 gate (:9-10, :45), ds4_w4a8_kl.py, amd_ds4mm3_rerun.sh), plus harness/win4.sh (flock +
  the 8091-8099 cleanup trap), release_gate.py's per-host blocks (mangonel's llama-swap stop/start +
  /tmp/mangonel.hold, Paul's by-pid rules + /tmp/paul.hold), docs/P100-TESTING.md (~30 minutes, :6),
  docs/S3-9070-CPU-LANE.md, tests/ds4_elastic_group_test.cpp.
- The report's own claims: the three commits touch only their named paths (numstat verified), no
  trailers, the PLAN uncommitted (info/exclude:938), the report force-added past info/exclude:939
  (confirmed via git check-ignore - the house way), the line counts (368/506 per the diff; the two
  files lack trailing newlines so wc reads one less - NIT-2), and the corrections section is true
  (the 59/50 figure reproduces; the snapshot claim reproduces).

**Range-wide:** no secrets in the added lines (the one "api_key" hit is the docstring's "no
api_key"); the absolute paths in the added lines (/tmp/mangonel.hold, /tmp/paul.hold,
/opt/llm/saguaro/...log, the disclosed-unread CARD-BATCHES.md) are house-rule prose describing the
production protocol - the same names release_gate.py/win4.sh/INT-136-LIST carry - or the input the
run was forbidden to read; switch_ab.py's own default --out is relative (scratch/switch-ab-<load>).
serve/qfn_engine.py and every generated file: untouched by the plan's work.

## Findings

### MEDIUM-1 - MG-1's row misdescribes its branch twice; run verbatim it false-FAILs every clean run

docs/design/CARDPLAN-1.3.6.md:204 (MG-1), the worked example at :189, and switch_ab.py's docstring
example (:11-13) all say `--off SAGUARO_BURST_WIDE=0 --on SAGUARO_BURST_WIDE=16 --need-line
'SAGUARO_BURST_WIDE'`, and the row's PASS needs say "the on arm's start line carries the width".

(a) The need-line cannot appear. The engine emits no start line carrying SAGUARO_BURST_WIDE or the
wide window's width: `burst_wide_on()` reads the env silently
(engines/qfn/include/strata/kernels/verify_kernels.hpp:44-48), no fprintf in engines/qfn names the
switch or the cap (the "wide" prints that exist are dequant_wide_parity/resident_plan_parity's own
test output), and the server writes nothing of its own into the engine log for QFN (the narrate_start
thread prints to the server window, server.py:1600-1620; only ik2's stdout is mirrored into the
engine log, server.py:1939-1948). The branch's own card check gated on the SPEC_TRACE rows and
token identity, not a start line (REPORT-burst-b1, commit d2fc8cef8: "a note fires when the wide arm
never traced past 8"). A manager who passes `--need-line 'SAGUARO_BURST_WIDE'` as written gets the
H1 gate failing a clean run: "the ON arm's log lacks the need-line(s) ... the switch never took
effect" (switch_ab.py:489). MG-1 should carry no need-line (the identity gate + the CPU policy/sizing
tests carry the load) or name the SPEC_TRACE evidence instead.

(b) `=16` is not the on value. The switch is boolean - `v[0] == '1'` (verify_kernels.hpp:47); the
branch's own card script used 0 vs 1 (d2fc8cef8), and generate.cpp:3029's comment says
"SAGUARO_BURST_WIDE=1, default off". "=16" turns it on only by accident (the first character is '1'),
reads as a stale width (burst-b1's 16 - burst-b2 raised the cap to 64, kVerifyWideMaxT,
verify_kernels.hpp:29; the stale 16 even survives in a comment, native_expert.cpp:294, flagged as
N2 in burst-b2's own review 08d1ae41d), and a manager who "corrects" it to the real cap (=64) would
silently switch the switch OFF. The on value is 1.

Neither is the tool's fault (the tool does what it is told); both are run-sheet defects that move an
outcome if followed, hence MEDIUM and hence the fix-before-first-window note. The other 28 loads'
rows carry no comparable defect (MG-4/MG-3's need-lines sit on pending branches and cannot be
checked here - the plan says so via their state column).

### LOW-1 - MG-6 names a switch the branch deliberately does not carry

docs/design/CARDPLAN-1.3.6.md:209 groups `SAGUARO_IK2_LANE_TUNE=0,SAGUARO_IK2_LANE_WAIT=0` in the
off arm. LANE_WAIT was NOT ported: bl49's REPORT (f391562f5) lists "what was NOT ported on purpose
(SAGUARO_IK2_LANE_WAIT / ik2::lane::relax - not among the plan's steps ...)", and bl49's review
(bf24f460b) confirms "LANE_WAIT/relax omitted as the report says". The name appears nowhere in the
tree except this plan (grep). Inert at runtime (an env nobody reads), but the run sheet presents it
as part of the load's switch family; drop it from both arms.

### LOW-2 - PP-1's branch-state cites the wrong branch's fix commit

docs/design/CARDPLAN-1.3.6.md:256 says of q1-s1-p40-qfn-rows: "FIX-FIRST discharged; the review's
H-2 fixed at `b6d0a9c7e`". b6d0a9c7e is S4's - q1-s4-p40-read-path's (PP-2's branch) "S4 fix
(REVIEW High-2)" - and is not on the S1 branch (git branch --contains). The S1 branch's FIX-FIRST
review (eb50c1e75) carried one blocker + one high, fixed at afbacc28f (STRATA_HD) and f59701e32
(the CUDA-only device branch), per its fix report 0c86a5e98. "FIX-FIRST discharged" itself is true
(the branch is merged, #31); the citation is misattributed - cite afbacc28f/f59701e32 (or just the
fix report).

### LOW-3 - MG-8's knob `TP_SAVE_TOK=20480` exists in no tool in the tree

docs/design/CARDPLAN-1.3.6.md:211 probes with "`save_restore.py` at `TP_SAVE_TOK=20480` under
`--tp`". save_restore.py's sizing knob is `--max-tokens` (tools/card_tests/save_restore.py:134,
park_build.MAX_TOKENS; there is no TP_SAVE_TOK env anywhere in tools/, and the plan's own rc135
knob list at :168-170 does not carry it either); bl5's report says "save at 20K" without naming any
env (REPORT-bl5-mm3-saves-tp.md:102). A manager following the sheet literally hunts a knob that is
not there. Name the real knob (--max-tokens 20480, or the rc135 driver's own name if it has one -
the drivers are not in git to check).

### LOW-4 - MT-4/MT-5's need-line gate cannot cover every switch in the group

The rows say "the on arm's lines carry the fusions" (MT-4, :236) / "the pins" (MT-5, :237), but two
of the six fusions and one of the two pins are silent env reads with no start line: DS4_ROUTE_WARP
and DS4_PUB_FOLD (src/ds4/ds4_kernels.cu:4335-4343, static getenv lambdas, no fprintf) and
SAGUARO_GLM_X3_OVERSUB (src/core/glm_fast_path.cu:3153-3156). The lines that DO exist: DS4_HC_MSN
(ds4_model.cu:4575-4576), DS4_X_EARLY (:4585), DS4_FIN_FOLD (:4594), DS4_KV_ONE (:4602),
SAGUARO_GLM_CPU_PIN_1S (glm_fast_path.cu:4325). A manager passing all six as need-lines gets a
permanent false FAIL. Say which lines gate which switch (the plan already does this well for MG-14).

### LOW-5 - out_guard refuses an --out that IS an install tree, not one INSIDE one

switch_ab.py:216-223 checks `(out / "saguaro.py").exists()` on the --out folder itself, while the
docstring (:217 "An --out inside a tree that has ...") and the plan (:93-95 "never inside a tree
that has a `saguaro-*.json` next to `saguaro.py`") say "inside". The 189 GB incident's shape
(--out == the install root) is caught; a subfolder of an install is not. Align the code (walk the
ancestors) or the wording.

### NIT-1 - dead code

switch_ab.py:71 defines `ROOT = Path(__file__).resolve().parents[2]`, never used (cardrun has its
own). Drop it or use it.

### NIT-2 - no trailing newlines

tools/card_tests/switch_ab.py and docs/design/CARDPLAN-1.3.6.md both end without a newline (wc -l
reads 505/367 against the diff's 506/368 - the report's counts match the diff). The house pattern
is a final newline (bl49's review flagged the same on its two files).

### NIT-3 - docs/CHANGELOG.md does not exist

CARDPLAN-1.3.6.md:32 and REPORT-rc136-cardplan.md:43 cite "docs/CHANGELOG.md"'s 1.3.6 section; the
file is the repo-root CHANGELOG.md (the section at CHANGELOG.md:22). Citation drift only - the
section and its lines are exactly as described.

### NIT-4 - two crash paths bypass the one PASS/FAIL line

write_arm_config runs outside the inner try (switch_ab.py:449): a failure there (disk, permissions)
propagates past the verdict block as a traceback, with no PASS/FAIL line and no results written -
against the plan's own "A FAIL names itself" rule (:337). port_guard's `int(cfg.get("port") or 0)`
(:211) likewise traces on a non-numeric config port. Wrap both; minor for a card tool.

### NIT-5 - the row's switches cell shows only the ON value

switch_ab.py:406 merges `{**off_env, **on_env}` for the row, so a toggle load's row reads
"SW=16" where the decode column reads "off->on" - the off value is lost from the row the manager's
table reads (runs.jsonl/results.json carry both arms). Cosmetic; consider "0->16" in the cell.

## GPU work - left to the manager (nothing here was run, by me or the coder)

The plan's "Left for the manager" section (CARDPLAN-1.3.6.md:341-352) and the report's list stand
in full: every load on its box in the plan's order (mangonel -> mortar -> Paul's P40 -> the P100
host, the Mac whenever its window opens; fixes first, speed-claim pairs last, port_batch last per
host); the four `port_batch.py --host t4|amd|p40|mac` runs after #103 merges, with the hy4-lend
NUMERICS_CHANGING fix (or hy4-lend by hand) and the glm-hc3-deadlock grading on amd; the guided
control arms (the mm3-tp control + the 100K/262144 exit times, the ds4-ep refused shapes, the holder
mode); the P100 host's first-run batch (docs/P100-TESTING.md's protocol); the Mac CI half
(check_non_linux.py + macos.yml). MG-1 is not runnable as written until MEDIUM-1 is fixed.

## Hygiene of this review

Read-only except this file (force-added past the shared info/exclude that names it at :42, the
house way); no code edited; relative paths only, no cd, no git stash, no pkill/pgrep -f; nothing
read, listed or written outside the worktree (the shared .git info/exclude's line numbers came from
git check-ignore's own output - the disclosed mechanism the sibling reviews use); no GPU of any
kind; no test module run (the plan names none); scratch under ./scratch/ only; no sub-agents.