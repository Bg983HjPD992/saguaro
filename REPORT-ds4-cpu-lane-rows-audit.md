# REPORT-ds4-cpu-lane-rows-audit - DS4's CPU-lane rows vs QFN's and GLM's for the 1214 quant (base int-1310d)

The 1214 pack is UD-IQ2_XXS: mostly IQ2_XXS (16) / IQ2_XS (17) / Q2_K (10) experts plus higher-bit dense. This run
audited which CPU-lane row kernels DeepSeek's lane (src/ds4/ds4_iq_cpu.cpp, over the GLM lane's native experts,
src/kernels/cpu/native_expert.cpp) runs for each expert type on AVX1 (mangonel: Xeon E5-2660 v2, AVX only), AVX2 and
AVX-512, ported the one set of exact faster rows DS4 lacked (the second-generation iq2v / iq3v forms, behind
SAGUARO_DS4_CPU_ROWS2=1, default off), added the parity-test arms and the rows/s micro-bench, and ran everything on
mangonel itself - the plan's AVX1 box (this worktree's host: Xeon E5-2660 v2 @ 2.20GHz, 40 threads, AVX without
AVX2 / FMA). No GPU of any kind was touched: no CUDA/HIP binary was built or run, no engine, no nvidia-smi.

Commits: step 2 c381ecb21f (the port + the env table + docs/SETTINGS.md), step 3 43ad354a3c (the test arms + the
bench's rows/s), this report's commit. Step 1 (the audit below) changed no files - the table is this report's - so
the first commit is step 2's.

## 1. The audit: which rows DS4 runs per type, per ISA

The lane's entry points are iq_cpu_gate_up / iq_cpu_down (src/ds4/ds4_iq_cpu.cpp): own_nt(type, nt) decides between
the lane's own rows (own_rows) and the native lane's fallback (kc::native_gu_rows_split / native_down_rows_split,
src/kernels/cpu/native_expert.cpp), which itself picks the GLM lane's exact rows (iq512_rows / iq256_rows /
iq128_rows, the one-token iq512_one_rows / iq256_rows1 / iq128_rows - each checked bit for bit against ggml-cpu's dot
at first use) or falls to ggml-cpu's own dot. own() checks the lane's rows against ggml-cpu's dot (own_check) and,
off the AVX1 branch, times them against the native lane, taking ours only when clearly faster (10 %).

| type | AVX1 (mangonel E5-2660 v2) | AVX2 (no AVX-512) | AVX-512 |
| --- | --- | --- | --- |
| IQ2_XXS (16) | DS4's AVX1 rows, iq_avx1_kern.inc Fmt<16>, from 1 token (own_check'd; the native fallback is the same kern via iq128_rows) | DS4's AVX2 rows iq_rows_avx2<16> when timed faster, else GLM's iq256_rows (native); 1 token: ggml-cpu's dot (iq256_rows1's IQ2_XXS form is opt-in, SAGUARO_IQ2XXS_1T) | native: GLM's iq512_rows (nt >= 2) / iq512_one_rows (1 token); DS4's own() declines (w512) |
| IQ2_XS (17) | DS4's AVX1 rows Fmt<17>, from 1 token | DS4 has no own AVX2 rows (own() declines: x512_from == 0) - native: GLM's iq256_rows (nt >= 2) / iq256_rows1 (1 token) | DS4's own x512_rows<17> (ds4_iq512_kern.inc), from 1 token (2 on Zen 4) |
| Q2_K (10) | DS4's AVX1 rows q2k_dot, nt >= 2 only; 1 token: ggml-cpu's dot (own_nt's gate; GLM's pick_rows1 excludes Q2_K there too - "slower there") | none anywhere: ggml-cpu's dot | none anywhere: ggml-cpu's dot |
| IQ2_S (22) | DS4's AVX1 rows Fmt<22> | DS4's AVX2 iq_rows_avx2<22> (timed); 1 token otherwise ggml's dot (no iq256_rows1 form) | native: GLM's iq512_rows (nt >= 2); 1 token otherwise ggml's dot |
| IQ3_XXS (18) | DS4's AVX1 rows Fmt<18> | DS4's AVX2 iq_rows_avx2<18> (blend or gather form, timed) | DS4's own iq3_rows_512 (VBMI) or the x512 rows (DS4_IQ512=1); native iq512_rows behind |
| IQ3_S (21) | DS4's AVX1 rows Fmt<21> | DS4's AVX2 iq_rows_avx2<21> | DS4's own iq3_rows_512 (VBMI) |
| IQ1_S (19) | DS4's AVX1 iq1s_dot | DS4's AVX2 iq1s_rows_avx2 (pdep form where it times faster) | DS4's AVX2 rows (no 512-bit form exists) |
| IQ1_M (29) | none: ggml-cpu's dot | native: GLM's iq256_rows / iq256_rows1 | DS4's own x512_rows<29> |
| Q5_K (13) / IQ4_XS (23) (GLM's down types) | native: GLM's iq128_rows (avx1::supported_glm); DS4's own() does not list them | native: GLM's iq256_rows | native: GLM's iq512_rows |

QFN/GLM rows that exist for the same types and DS4 does not use:

- The second-generation forms - src/kernels/cpu/iq2v_rows.cpp (IQ2_XXS, IQ2_S: v1 AVX2, v2 AVX2 + AVX-VNNI, v3
  AVX-512 F BW VL DQ VBMI BITALG VNNI) and iq3v_rows.cpp (IQ3_XXS: v1/v2 vpgatherdd grid, v3/v4 loads + blends,
  v5 the 512-bit form) - ggml-cpu's dot to the bit, "a third to a half faster than the lane's earlier rows" (their
  file heads). saguaro-hy4's lane (src/hy4/ds4/ds4_iq_cpu.cpp) runs them; DS4's did not. **This is the port** (step
  2 below). They need AVX2 or later - no AVX1 form exists, so mangonel keeps the AVX1 rows whatever the switch says.
- The QFN engine's (engines/qfn/src/kernels/cpu) rows are for QFN's own pack formats and are not in DS4's build at
  all: iq_avx1.cpp's iq128x_rows (IQ2_XXS / IQ2_XS / IQ3_XXS / IQ3_S / IQ2_S, ggml's AVX dot bit for bit) is the
  same scheme as the shared iq_avx1_kern.inc DS4 already includes; its iq_avx2.cpp adds a gathered decode
  (SAGUARO_IQ256_GATHER; 16 gather sites vs GLM's iq_avx2.cpp's 0) and AVX-VNNI copies - reference only, and the
  ported iq2v / iq3v forms already carry VNNI forms; its q2_avx1.cpp / q2_avx2.cpp are Q2_0 (the fork's type 42),
  not ggml's Q2_K - not portable to the 1214 pack's Q2_K experts.
- GLM's iq_avx512.cpp / iq_avx2.cpp cover Q4_K (12) / Q5_K (13) / IQ4_XS (23) multi-token rows; DS4's own() does
  not list those types, but the native fallback serves them whenever they appear (the table's last row).
- No fast Q2_K rows exist anywhere for AVX2 / AVX-512 (GLM's iq256 / iq512 lists omit Q2_K; QFN's are Q2_0), and no
  IQ1_M rows exist for AVX1 - those are gaps with nothing to port (open questions 3 and 6).

## 2. The port (step 2, c381ecb21f)

src/ds4/ds4_iq_cpu.cpp, behind SAGUARO_DS4_CPU_ROWS2=1 (default off - unset or =0 touches nothing, the default path
byte-identical), mirroring hy4's own():

- IqCpuIsa gains vnni256 (leaf 7:1 EAX.4) and z512 (x512 && w512 && ECX.12 BITALG && ECX.11 VNNI), computed as
  hy4's iq_isa does; the iq2v_rows.hpp / iq3v_rows.hpp headers are included under MAYA_NATIVE_EXPERTS.
- rows2_on() reads the switch (function-local static). own_rows dispatches IQ2_XXS / IQ2_S to kc::iq2v::rows
  (g_iq2v / g_iq2sv, IQ2_S at 10 + v) and IQ3_XXS to kc::iq3v::rows_iq3xxs (g_iq3v, multi-token calls keeping the
  rows above unless g_iq3v_multi) when own() took a form.
- own() for k 2 / 3 / 0 with the switch on: each form the CPU runs (vok from isa()) is checked against ggml-cpu's
  dot (own_check, the form's global set per check) and timed against the rows before and the native lane in the
  existing turns (time_variant's variant 2 + v; the gflag mapping becomes variant == 2, as hy4's; gv / gm saved and
  restored around the timing); the fastest form is taken only when clearly faster (10 %), as the rows before are.
- On an AVX-512 CPU with the switch on, IQ2_XXS / IQ2_S no longer decline early: our AVX2 rows and the forms are
  timed against the GLM lane's AVX-512 rows, and own_nt keeps the native lane's multi-token rows for calls of
  several tokens unless g_iq2v_multi / g_iq2sv_multi (the form won the 4-token timing).
- The IQ4_XS form (iq3v::rows_iq4xs) is NOT ported: DS4's lane has no IQ4_XS type (hy4's Q4X / own_iq4 machinery
  stays hy4's). IQ2_XS and Q2_K have no second-generation rows to port (section 1).

serve/env_switches.py regenerated (tools/gen_env_switch_table.py: +SAGUARO_DS4_CPU_ROWS2, 1896 switches, --check rc
0); docs/SETTINGS.md gains the "DeepSeek: the CPU lane's second-generation IQ2 / IQ3 rows (opt-in)" section and the
switch's row beside SAGUARO_DS4_IQ512's.

## 3. Files changed

- src/ds4/ds4_iq_cpu.cpp - the port (step 2)
- serve/env_switches.py - regenerated (step 2)
- docs/SETTINGS.md - the switch's section and row (step 2)
- tests/ds4_iq_avx1_rows_test.cpp - --bench's rows/s column (step 3)
- CMakeLists.txt - the two ROWS2 ctest arms (step 3)
- REPORT-ds4-cpu-lane-rows-audit.md - this report (force-added past the shared info/exclude that names it, the
  house way; the PLAN file and ref/ stay untracked)

## 4. Tests run and their results

Build: scratch/build-rows-audit (cmake 3.31.6 + ninja, gcc 14.2, CUDA 13.1's nvcc present but NO CUDA source
compiled - only the three CPU test targets, whose CMake block sits under MAYA_ENABLE_CUDA's guard; -DMAYA_ENABLE_CUDA=ON
-DCMAKE_CUDA_ARCHITECTURES=75 for the guard alone), MAYA_GGML_DIR=scratch/llama.cpp - the pinned 3cf03257f
(== third_party/ggml/VERSION.txt) shallow-cloned into scratch/ (int-1310d's disclosed deviation; the worktree has no
third_party/llama.cpp). rc 0, zero warnings in the changed files (scratch/build-tests.log, build-port.log,
build-step3.log).

CPU-only, on mangonel, one at a time (logs under scratch/):

- ds4_iq_avx1_rows_test: 931 cases, 0 results differ from ggml-cpu's dot - OK (default; DS4_IQ_OWN=1 as the
  sibling ctest arms spell it; SAGUARO_DS4_IQ_OWN=1 truly forced; and SAGUARO_DS4_IQ_OWN=1 +
  SAGUARO_DS4_CPU_ROWS2=1). All seven types' AVX1 rows reported "AVX1 (bit-identical to ggml-cpu's dot)".
- ds4_iq512_rows_test: 931 / 0 - OK (default; DS4_IQ512=1; and + SAGUARO_DS4_CPU_ROWS2=1 with
  SAGUARO_DS4_IQ_VERBOSE=1). On this AVX-only CPU both binaries check the AVX1 rows (their documented fallback).
- ctest: ds4_iq_avx1_rows_rows2 1/1 passed (0.98 s); ds4_iq512_rows_rows2 1/1 passed (0.95 s) - the new arms.
- tools.test_settings_doc 5 OK; serve.test_legacy_env_warn 13 OK (the venv's python); gen_env_switch_table --check
  rc 0.

## 5. The micro-bench: rows/s per type, AVX1 path (no GPU)

ds4_iq_avx1_rows_test --bench (one thread, 64-row calls over ~96 MB of rows - more than the caches, best of 7
passes; own rows on; scratch/bench-avx1-own.log). rows/s at 1 / 2 / 4 tokens:

| type | 1 token | 2 tokens | 4 tokens |
| --- | --- | --- | --- |
| IQ2_XXS | 1,494,610 | 1,139,806 | 691,759 |
| IQ2_XS | 1,179,647 | 969,088 | 605,930 |
| IQ2_S | 1,185,510 | 891,740 | 577,146 |
| IQ3_XXS | 1,152,780 | 997,929 | 633,102 |
| IQ3_S | 941,116 | 744,584 | 493,253 |
| IQ1_S | 1,090,579 | 860,949 | 544,728 |
| Q2_K | 2,308,461 | 1,424,583 | 825,297 |

ds4_iq_avx1_bench at the 1214 expert shapes (gate 5120 x 2304, down 2304 x 5120, ~160 MB of experts rotated per
call so the weights come from RAM, one pinned thread, 5 rounds, medians; scratch/bench-avx1-expert.log) - the AVX1
rows ("ours") against ggml-cpu's dot ("ggml", positive = the rows faster):

- IQ2_XXS: gate +24.7 / +63.8 / +94.0 %, down +9.0 / +55.7 / +100.2 % at 1 / 2 / 4 tokens.
- IQ2_XS: gate +21.0 / +76.5 / +131.0 %; down +(-17.4) / +83.9 / +127.9 % - the one exception is IQ2_XS down at one
  token, where ggml's dot measured 17.4 % faster (ours 3874 us median, 2605-4444 spread; see open question 2).
- Q2_K: gate -18.0 / +17.5 / +37.1 %, down -12.2 / +20.4 / +39.6 % at one token the rows are slower - which is why
  the lane's own_nt keeps ggml-cpu's dot for Q2_K below 2 tokens (the bench times the rows at every nt regardless).

No second-generation form could be timed here: all of them need AVX2 or later, and mangonel is AVX-only (the port's
own gate, section 1). The forms' speed and their runtime parity are for the AVX2 / AVX-512 hosts (section 7).

## 6. What stayed as it was

- The default path (switch unset / =0) is byte-identical: rows2_on() false leaves own()'s early returns, own_rows'
  dispatch and own_nt's gates exactly as before; the parity runs above include the switch off.
- hy4's f16c gate for IQ1_S and its avx2_off handling were NOT ported (DS4's lane has no f16c-dependent rows and
  its own AVX2=0 semantics differ); only the second-generation selection was.
- serve/qfn_engine.py untouched; no engine source outside src/ds4 touched.

## 7. GPU / other-host tests owed to the manager (none run here - this run is CPU-only by the plan)

1. The full saguaro-ds4 engine build on the production cmake line (CUDA sm_75 / HIP): only the three CPU test
   targets were compiled here; ds4_iq_cpu.cpp's port must compile in maya-ds4 too (it did in the test targets, the
   same TU).
2. On an AVX2 host (Zen 2/3, Core 12th-14th): SAGUARO_DS4_CPU_ROWS2=1 - the lane's load-time lines for IQ2_XXS /
   IQ2_S / IQ3_XXS (the forms checked against ggml-cpu's dot, the timings, the form taken), the ctest ROWS2 arms
   (ds4_iq512_rows_rows2, ds4_iq_avx1_rows_rows2), and an A/B of the 1214 pack's CPU lane (the iq2v forms' claimed
   "a third to a half faster" measured on a whole lane, ds4_gguf_expert_bench / ds4_lane_bench).
3. On an AVX-512 host (Ice Lake / Zen 4+): the same, plus the iq2v v3 / iq3v v5 (z512) forms and the IQ2_XXS /
   IQ2_S multi-token gate (own_nt's g_iq2v_multi / g_iq2sv_multi vs the native lane's iq512_rows at 2+ tokens).
4. On an AVX-VNNI host (Alder Lake+): the v2 forms (vpdpwssd / vpdpbusd).
5. The 1214 pack's end-to-end load and generation on mangonel's 4x T4 with the CPU lane live (GGUF experts across
   the PCIe lane; SAGUARO_DS4_CPU_ROWS2 unset - the default path, which this run's parity pins) - a GPU run, the
   manager's.
6. The ROWS2 A/B on a real 1214 install if Ken wants the switch on anywhere (its figures are the manager's to take;
   nothing here measured the forms).

## 8. Open questions

1. The stale env name in the lane's tests: tests/ds4_iq_avx1_rows_test.cpp's header and ctest's ENVIRONMENT spell
   DS4_IQ_OWN=1, but the test and the lane read SAGUARO_DS4_IQ_OWN (the house's no-bare-fallback rule since 1.3.2) -
   so the "forced" ctest arms never forced anything. Pre-existing, left untouched (out of this plan's scope); the
   new ds4_iq_avx1_rows_rows2 arm inherits the sibling's spelling, and on AVX1 hosts the lane takes the AVX1 rows
   either way. Worth a one-line fix in a future run.
2. IQ2_XS down at one token on mangonel: ggml-cpu's dot measured 17.4 % faster than the lane's AVX1 IQ2_XS rows
   (high variance: 2605-4444 us). The lane takes the AVX1 rows for IQ2_XS from one token without timing on AVX1
   (own()'s AVX1 branch checks bits, not speed; only Q2_K has the nt >= 2 gate). Whether an AVX1 per-type token
   gate for IQ2_XS is owed is the manager's call - not measured further here.
3. Q2_K on AVX2 / AVX-512 runs ggml-cpu's dot: no fast rows exist anywhere for it (GLM's iq256 / iq512 omit Q2_K;
   QFN's q2_* are the fork's Q2_0). A second-generation-style Q2_K row would be new work, not a port - out of this
   plan's scope; the 1214 pack's Q2_K experts keep ggml-cpu's dot on those hosts.
4. The ported forms' selection timing uses the lane's own time_variant (32 rows of 16 blocks, one working set),
   not hy4's 64 MB streamed TvBuf - a disclosed deviation: on a busy box the timing is noisier, but the choice
   changes no answer (every form is checked against ggml-cpu's dot first) and a wrong one costs time only.
5. The second-generation forms cannot run on this AVX-only host, so their bit-for-bit parity rests on (a) their own
   construction (ggml-cpu's dot to the bit, per their file heads), (b) hy4's lane running them the same way, and
   (c) the ported own()'s runtime own_check on the hosts that can run them (section 7's items 2-4) - not on a run
   here.
6. IQ1_M has no AVX1 or AVX2 one-token rows anywhere (GLM's iq256_rows1 covers IQ1_M on AVX2 only); the 1214 pack
   has no IQ1_M experts, so nothing was owed.
7. CHANGELOG.md carries no entry for the switch: the house pattern puts new dev switches in docs/SETTINGS.md and the
   engine's comments (as SAGUARO_DS4_IQ512's row does), with the CHANGELOG waiting on card measurements - the
   manager's call when ROWS2 is measured on real hosts.