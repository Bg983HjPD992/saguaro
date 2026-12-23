# REPORT-rc2-test-leftovers - the three rc2 test problems, settled on the box, CPU only

Base: saguaro/q1-rc2-test-leftovers at 218c0b7e4b. Machine: the 2-socket Xeon E5-2660 v2 box
(40 logical CPUs, 2 NUMA nodes, no AVX-2), serving other work throughout (loadavg 43-143 across
this run's window). No GPU, no engine, no nvidia-smi. Committed after each item; named-path adds,
no git add -A; scratch/ for every log.

| item | file(s) | commit | verdict |
|---|---|---|---|
| 1. the Start error | tools/test_setup_dash.py | 2319652516 | the test, not the code |
| 2. the two red rename gates | tools/saguaro/rename_rules.py | 77ecf8f4fb | the exception list, not the checks |
| 3. pool_tasks_test's 940/1796 s | engines/qfn/src/kernels/cpu/pool_tasks_test.cpp, engines/qfn/CMakeLists.txt | b21e1d9567 | the test's schedule, not the pool |

## Item 1: tools/test_setup_dash.py's "Start" error - the test, not the code

Root cause: maya.start() ends in card_hold_refusal() (saguaro.py), which reads the machine's own
card-hold folder (/run/saguaro/cards.hold.d, or /tmp/saguaro/cards.hold.d when SAGUARO_HOLD_DIR is
unset - card_hold.py hold_dirs). This box serves other work and holds its cards: the holds there are
notes, and a note goes through setup.say() -> UI.say() - which the Start tests' fake UI
(SimpleNamespace with serve only) does not have, hence AttributeError; and a live hold would have
refused the start outright (exit 75). The production code is right: a box holding its cards must
say so and must not start.

Fix, in the test only: Start.setUp now points SAGUARO_HOLD_DIR at an empty temporary folder for the
duration of each test (the isolation tools/test_card_hold.py already uses), so no machine state
reaches any Start test. The same module's IdleScreen test had also failed once on this loaded box
(drain_every still 0.05 after its fixed 1.6 s pause - on a load-86 box the timers run late); it now
waits, bounded at 10 s, for both idle timers to actually slow. Assertions unchanged.

Result: tools.test_setup_dash 45 OK (was 43 OK + 1 error + 1 failure).

## Item 2: tools/test_rename_upstream.py's two red checks - the exception list, not the checks

Root cause: all 58 files that rename_upstream.py --check and rename_internal_maya.py --check flagged
name the QFN engine's real strata side from outside engines/qfn - its strata:: namespaces, the
strata/... headers the runtime layer includes and the tests pin, its strata_* CMake targets and
STRATA_* macros, the _strata_queue_deadline contract serve/qfn_engine.py reads, the calibrate
driver's live strata family's STRATA_FLAGS/_strata_gain, the SGPK writer's STRATA_MAGIC - or quote
the 12-22 untracked include/strata incident verbatim. A strata->maya pass would make each of those
texts false. The checks were right to flag them; the exception list was incomplete. Every referenced
QFN header, namespace and target was verified to exist.

Fix, the house remedy (rel-1311-checks / int-140b2: "the exception list, not a reword"): 58
EXC_TEXT entries in rename_rules.py, one-line reason per entry, kept and reported by --check. Each
pattern holds before AND after rename_folders.py runs - tried both: the main worktree and a scratch
clone under scratch/wt-after with the script applied (1398 files rewritten, include/maya ->
include/saguaro, engines/qfn/{,metal/}include/strata -> saguaro_qfn): its path rewrites leave the
strata:: and word forms that keep masking, the path forms then rest; the glimmer_splitk.hpp entry
rides the existing mirror line to its include/saguaro place. The sgpk_pack entry splits its name
(r"STRATA_" + r"MAGIC", the file's own trick) so names_check finds no complete old name there -
names_check --check stands at its base 63 pre-existing issues, none from this change.

Result: tools.test_rename_upstream 37 OK before AND after the script (was 35 OK + 2 failures);
both --check gates EXIT 0 in both tree states. No check dropped, no assertion weakened, no tree text
touched. The script itself was not run on the main tree (it is applied last, by the manager).

## Item 3: pool_tasks_test's 940 s and 1796 s - the test's schedule, not the pool

What the plan asked: find why (spinning workers fighting for cores?) and get the test under 2
minutes on a busy machine with the same coverage; do not change the pool unless a real fault is
found. No fault was found; pool.cpp is untouched.

Why it was slow: the test is compute-bound - ~94% of the work is the n = kMaxSplitMulti+1 = 513-
expert section (~11.8k tokens per run, ~120 runs across the pool configurations) - and on a CPU
without AVX-2 the Q4_0 rows fall through to ggml-cpu's generic vec_dot (~2 GMAC/s a core; the
earlier report's sampled stacks, 9f40d57d06, show workers computing under native_gu_rows/
native_down_rows while the host waits - not spinning, not a hang; the pool's 60 s stall detector
never fired). But the schedule gave the machine 1-5 threads: the 28-configuration parity grid and
the 32-configuration NUMA-split grid ran one pool at a time on a 40-logical-CPU box. This run's
per-section timing of the parallel build (scratch/diag-run.log, loadavg ~100) puts 194 s of the
249 s in the two n=513 matrices alone (grid 109.3 s, NUMA 84.6 s; baseline+slots 28.4 s, stage
18.5 s, linux/sysfs 3.4 s, n=1+n=7 ~5 s).

The fix, in the test's schedule only: each configuration now runs on its own thread over its own
output buffer and jobs copy (the pool writes the jobs' out pointers, so concurrent configs must not
share them); run_matrix() drives both matrices in waves of 32. Every comparison, failure message and
counter is the sequential version's - the final line still reads 760 bitwise comparisons / 192
NUMA-split. Two things needed care: g_numa_plan / g_numa_owner are process globals (pool.cpp), so
the NUMA section's construct+assert and diag+destroy critical sections run under a mutex while the
runs themselves are concurrent; and a pool captures its plan and spin knob at construction, so the
grid's pools are built before the NUMA-split env is set - the sequential version's env ordering is
preserved exactly, and the runs read neither again. The pool was not changed: its partitioning is
per-pool state, independent of the schedule (the stage-pool section, untouched, proves two pools
side by side give the same bytes).

Measurements on this box (standalone engines/qfn, Release, GGML_NATIVE, scratch/build-pool; every
run rc 0 with 760 bitwise comparisons, 192 NUMA-split, 22.8 GB peak RSS):

| run | wall | loadavg during | note |
|---|---|---|---|
| ctest (the plan's frame) | 113.86 s | ~81 | TIMEOUT 900 registered, 100% passed |
| direct | 117.09 s | ~68-74 | |
| direct | 130.70 s | ~47-72 | |
| direct | 181.18 s | ~73-101 | |
| direct | 182.09 s | ~43-110 | |
| direct | 187.40 s | ~80-93 | pre-warning-fix build, same logic |
| direct | 249.17 s | ~89-114 | the timing-instrumented diagnostic build |
| direct | 336.26 s | ~130-143 | the earlier wave size 16 |

Before: 940 s and 1796 s (the plan's ctest runs) and 674-955 s (REPORT-pool-tests-under-load.md,
five runs) - the sequential schedule was not re-measured this run; those cover it. The fix is a
5-10x speedup at comparable or heavier load, and under 2 minutes twice at loadavg ~70-81 (the ctest
run and the 117 s direct run).

The wall time is now the machine's share, and that is the honest limit: the workers=1
configurations do the full 513-expert workload on one thread each, so at very heavy load (other
sessions' builds - this window reached 143) they are the long pole and the test takes 3-5 min. The
same-coverage work is ~4.25 TMAC; on this CPU's ~2 GMAC/s a core (no AVX-2 - documented design, the
iq128 row kernels cover only the IQ types, and the test's Q4_0 default is the coverage) that is a
~90-120 s floor on an idle box and more under load, whatever the schedule. Merging the two
matrices into one concurrent phase was modelled and rejected: removing the wave barrier is offset by
every config getting a smaller share, at materially more risk. Where the Q4_0 kernels vectorise
(AVX-2 or better) the test is far under 2 minutes, as the earlier report found for the sequential
version at 180 s.

The ctest TIMEOUT goes 1800 -> 900 and the comment now carries the fix and the new measurements:
the pool's own 60 s stall detector remains the hang guard, and 900 s is ~3.6x the heaviest measured
load.

Build: third_party/llama.cpp fetched by the repo's own setup.get_llama_cpp() at the pinned 3cf03257
(gitignored; the house pattern of p4-unit-17), configured standalone with
-DSAGUARO_GGML_DIR=third_party/llama.cpp passed CWD-relative, Release, tests ON, CUDA/HIP off,
built and run under scratch/ with nice -n 19. Zero compiler warnings.

## Checks run this session

- tools.test_setup_dash 45 OK (item 1); tools.test_rename_upstream 37 OK in both tree states, both
  rename --check gates EXIT 0 in both states, names_check --check at its base 63 (item 2).
- pool_tasks_test: 8 runs listed above, all rc 0 / ctest 100%, 760 comparisons every time; the
  ctest run validates the registered TIMEOUT 900 (CTestTestfile.cmake:252).
- HIP syntax check (the mandated command, never deferred): rc 0, 646/646 clean for gfx1201
  (app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/
  192/192, tests/ 75/75, tools/ 2/2) - scratch/hip-syntax-check.log. It also re-configures the
  top-level tree, so item 3's CMakeLists edit parses there too.

## GPU tests owed to the manager

None created or changed by this run - all three items are CPU-only (two Python test modules, one
CPU C++ test, one CMake comment/timeout). No CUDA/HIP binary was built or run, no engine started,
no nvidia-smi. The card-side owed list is unchanged from the base: whatever the manager runs on
the cards for rc2. The mixed-mode (modes 0-4 interleaved) section of pool_tasks_test still needs
AVX-512 VBMI and skips on this box - its coverage stays owed to a VBMI machine, as before; on such
a machine it runs sequentially inside the concurrent test, unchanged.

## Open questions

1. The 2-minute target is load-dependent, as the physics above shows: met at loadavg <~75 on this
   box (113.86 s and 117.09 s measured), 3-5 min at loadavg >~100. If the manager wants a hard
   bound regardless of load, the options are a coverage cut (the plan rules it out), an AVX1 Q4_0
   row kernel (a kernel change, out of this step's scope), or accepting the share-bound wall time.
2. Pre-existing, found via item 3 and not fixed (outside its scope): the fake-sysfs section's
   std::filesystem::temp_directory_path() throws when TMPDIR names a directory that does not exist
   - under ctest the test's CWD is the build directory, where a relative TMPDIR may not resolve,
   and the test then aborts on the uncaught filesystem_error (seen once, scratch/ctest-pool.log;
   re-run green after creating the directory). An invocation quirk, not of the pool or the new
   schedule; hardening it (create the directory, or fall back) is the manager's call.
3. names_check --check stands at its base 63 pre-existing issues (SAGUARO_* CSV drift), unchanged
   by item 2, as recorded there.
4. third_party/llama.cpp (gitignored) now exists in this worktree from the house fetch; later CPU
   builds reuse it, and the repo's own setup manages it.

## House rules

CPU only; no GPU/engine/nvidia-smi. Only the plan's named test modules were run, one at a time.
Every path read, listed or written is inside the worktree (relative paths), except the mandated
HIP check's own toolchain arguments. scratch/ for temp files and logs (scratch/final-*.log,
scratch/ctest-pool*.log, scratch/diag-run.log, scratch/hip-syntax-check.log, scratch/build-pool/).
Committed after each item; named-path adds, never git add -A; no attribution trailers; no
Co-Authored-By/Claude-Session/Assisted-by lines. No cd, no git stash, no pkill -f/pgrep -f. No
sub-agents; no questions asked. Nothing pushed (the manager's).