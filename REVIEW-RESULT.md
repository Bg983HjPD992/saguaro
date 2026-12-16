# REVIEW-RESULT-ds4-decode-once-experts.md

Verdict: MERGE-WITH-NITS
Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree; the change adds one env switch, one GPU test, docs and comments - no SPEC rule file to cite)

Diff reviewed: `git diff aaf9e5805a..HEAD` (aaf9e5805a68..540c3c0e4a): 4 commits (994aacad59 enumeration, 8a181a0843
switch + docs, 198bc8b259 the GPU test, 540c3c0e4a the REPORT), 8 files, +785 lines, no deletions. Against
PLAN-ds4-decode-once-experts.md and REPORT-ds4-decode-once-experts.md.

## Plan conformance (binding)

- Item 1 (read the DS4 decode expert GEMV path, list where a window re-decodes per entry; QFN reference quoted):
  **done** - 994aacad59, the enumeration comment above gate_up_kernel (src/ds4/ds4_iq.cu:956-987). The finding is
  that the premise does not hold in this tree, and I verified it independently: the window path groups a window's
  picks by expert (src/kernels/cuda/glm_fast.cu:7250-7254, "a verify window's experts, each once"; entries t * 8 + i),
  hands them to iq::gate_up / iq::down with ne_max = T (src/ds4/ds4_gguf.cu:2085, :2089), gu_ne / dn_ne pick
  NE >= T (src/ds4/ds4_iq.cu:1970-1990), and the kernel's Sub decode (pg.load / pg.get) sits outside the entry loop's
  sub_dot calls (src/ds4/ds4_iq.cu:1042-1069, :1139-1153) - each weight sub-block decoded once per group. The QFN
  citations check out: iq_kernels.cu's kq_split_on `v[0] == '1'` (:875), "They are never split_off" (:883-885), and
  the two SAGUARO_KQ_SPLIT=1 table rows at engines/qfn/src/core/nv_defaults.cpp:49 and :97 (the plan/report cite the
  file without its directory; the lines are right). The WinArgs contract citation ds4_model.cu:18015-18017 is there
  verbatim. kMaxEnt = 16 (ds4_gguf.cu:46), win_experts refuses T > kMaxEnt (:2043-2045), kWin = 16
  (ds4_kernels.cuh:22) - the chunk-loop-unreachable argument holds.
- Item 2 (port the decode-once structure behind SAGUARO_DS4_KQ_SPLIT=1, default off, bitwise the per-entry kernel,
  for the plan's four types): **done, with one deviation the manager must see** - 8a181a0843. The switch exists
  (SAGUARO_DS4_KQ_SPLIT, unset by default; kq_split_pin<T>() at src/ds4/ds4_iq.cu:1583-1596, hooked into gu_ne /
  dn_ne at :1971-1974, :1982-1985), the four types are exactly the plan's list resolved against the pack
  (IQ2_XXS, IQ2_XS, Q2_K, IQ3_XXS; tools/ds4/download_gguf.json:247's UD-IQ2_XXS expert list is IQ1_S / IQ2_XXS /
  IQ2_XS / IQ2_S / Q2_K / IQ3_XXS, less the IQ1_S / IQ2_S the plan does not name), and the per-entry baseline
  (gate_up_kernel<T, 1> / down_kernel<T, 1>) is bitwise the shipped dispatch by construction - I verified the
  accumulator claim in the kernel: each entry's chain is its own fma_no_contract accumulator over the same kb walk,
  lanes_sum depends only on RW, and the Sub decode is NE-independent (src/ds4/ds4_iq.cu:1024-1092, :1127-1161).
  **The deviation: the polarity is inverted** - =0 pins the per-entry baseline, unset / =1 keeps the shipped
  decode-once dispatch - where the plan says "=1 (default off)" reaches the decode-once side. The inversion is
  forced: since the tree already ships decode-once unconditionally (item 1's verified finding), the literal reading
  would make default-off the per-entry kernel, regressing the shipped path and violating this brief's own
  "behaviour with the feature OFF must be unchanged (byte-identical)" rule. The coder did not defer or skip the
  item; it is implemented in the only form that keeps OFF = unchanged, documented in the code
  (src/ds4/ds4_iq.cu:1569-1582), docs/SETTINGS.md's new row, and REPORT §6.4 (one-line edit if the manager prefers
  QFN's polarity). I judge this done-in-substance, not missing - but it is a plan deviation and goes to the manager
  for sign-off, not silently pasted.
- Item 3 (CPU/GPU parity test like iq_multi_parity's KQL arms): **done** - 198bc8b259, tests/ds4_iq_split_test.cu
  (455 lines), CMake-registered after ds4_q6k_mmv_bench (CMakeLists.txt:1235-1245, EXCLUDE_FROM_ALL, the same
  include/link shape as its neighbours, maya_kernels_cpu for ggml's reference values). It exercises the change for
  real: the pinned arm goes through set_kq_split(0) -> the pin in gu_ne / dn_ne, check 1 counts the pin's launches
  (tests/ds4_iq_split_test.cu:268-295), check 2 compares the arms bit for bit (:297-315), check 3 pins the shipped
  arm against a host double reference through decode_values (:317-426). Not run here - it needs a GPU, which this
  review may not use; the run is listed for the manager below and in REPORT §4-5. The plan names no CPU test module;
  the branch adds no host arithmetic (ds4_iq_cpu.cpp untouched), so the CPU-side pins are the switch-table checks -
  I re-verified their inputs by inspection: the name is in serve/env_switches.py (1896 switches, counted), in
  tools/test_settings_doc.py's ENGINE_CHECKED, and in docs/SETTINGS.md. I ran no test modules: the plan names none,
  and the instruction is to run only the plan's.
- Item 4 (list the card A/B for the manager - solo / 2 / 4 chats, clean build): **done** - REPORT §4 (the ctest,
  the split test, ds4_gguf_test both ways, the engine's two-arm x three-chat-count grid with the stderr witness and
  the two caveats) plus §5's owed-GPU list.

No test was changed from answered to refused/fails; no assertion weakened (the only test file is new). The
generated serve/qfn_engine.py is untouched; serve/env_switches.py's one-line addition matches the new literal
getenv. No locks added (two relaxed atomics and a function-local static - the magic-static init is thread-safe, no
nested acquire anywhere); the witness is a single fprintf(stderr) line, no interleaving hazard. No paths outside the
repo and no secrets in the diff (grepped). Working tree clean.

## Findings

Blocking: none.

Nits (none merge-gating):

1. tests/ds4_iq_split_test.cu:230 - the "shipped" arm is set with set_kq_split(-1), i.e. the environment's. If the
   manager runs the test with SAGUARO_DS4_KQ_SPLIT=0 in the environment, the shipped arm silently becomes the
   pinned arm and check 2 degrades to pinned-vs-pinned (check 1's delta and check 3 would still pass). set_kq_split(1)
   would make the arm hermetic. REPORT §4 says to run it with the switch unset, which avoids this - but the test
   should not depend on the runner's environment.
2. tests/ds4_iq_split_test.cu:42-44, :147-148 - the window does not match its own header comment or the engine's
   shape. The comment says "8 tokens x 4 picks ... e = t * 8 + i", but grp_ent is the identity 0..31, so with the
   kernel's xr = e >> 3 only token rows 0..3 of the 8 allocated xrows are ever read, and the groups (12 / 9 entries)
   exceed T = 8 - a shape the engine cannot produce (a group holds at most one entry per token, so at most T; the
   branch's own enumeration says so at src/ds4/ds4_iq.cu:972-974). The chunk loop the test therefore exercises is
   unreachable in production. Checks 2 and 3 remain valid for the switch's claim, but the test is looser than it
   reads; worth a comment fix or real t * 8 + i entries at the next touch.
3. REPORT §6.3 says launch_gu's PAIR form "fires at NE = 1" for IQ2_XXS; the condition at src/ds4/ds4_iq.cu:1939 is
   NE-independent for IQ2_XXS (PAIR fires at any NE; only IQ3_XXS's clause has NE == 1). The A/B description still
   holds (both IQ2_XXS arms take PAIR, so check 2's equality is unaffected), but the open question mis-states the
   trigger. Note also that at (512, 256) PAIR cannot fire (n_embd / 32 = 16 < 32, :1940), so the PAIR-vs-batching
   interaction is only exercised by IQ2_XXS at (5120, 2304), where both arms use it.
4. REPORT §1 cites "glm_fast.cu:7250-7279" and "nv_defaults.cpp:49, :97" without directories (src/kernels/cuda/ and
   engines/qfn/src/core/); the lines themselves check out. Citation hygiene only.

## GPU tests left to the manager (none run here - no-GPU rule)

1. `ds4_iq_split_test` on a T4 (built and up-to-date in scratch/build-ds4-split - I re-ran the target and cmake
   reports it current against the committed sources): expect five "ok" lines, taken +2, bits 0 differ, and the
   one-shot stderr witness. Run it with SAGUARO_DS4_KQ_SPLIT unset (nit 1 above).
2. `ctest -R ds4_iq_host_test` (CPU) on the box once - the decode_values pin the test's reference rests on.
3. The `ds4_gguf_test` suite both ways: with SAGUARO_DS4_KQ_SPLIT=0 and unset.
4. The engine A/B: clean nvcc 13.1 sm_75 build, solo / 2 / 4 chats, both arms per REPORT §4.4 - the engine has never
   run on this tree (REPORT §5.1); the first run is the witness.
5. The 8.x persistent-grid mix and graph-capture checks, REPORT §5.4-5.5 (the pin's types are not persistent types,
   so on the T4 this is inert; an 8.x card is where it is owed).

## What I verified myself

- The full diff, file by file (CMakeLists.txt, docs/SETTINGS.md, serve/env_switches.py, src/ds4/ds4_iq.cu,
  src/ds4/ds4_iq.cuh, tests/ds4_iq_split_test.cu, tools/test_settings_doc.py, the REPORT).
- The enumeration's load-bearing citations in-tree (glm_fast.cu:7250-7254, ds4_gguf.cu:46 / :2043-2045 / :2085 /
  :2089, ds4_kernels.cuh:22, ds4_model.cu:18015-18017 / :2250, iq_kernels.cu:875 / :883-885, nv_defaults.cpp:49 /
  :97) - all present and as quoted.
- The kernel structure behind the bitwise claim (per-entry accumulators independent of NE; Sub decode outside the
  entry loop; PAIR's NE-dependence) - src/ds4/ds4_iq.cu:996-1164, :1918-1990.
- The pack's expert list against the plan's four types - tools/ds4/download_gguf.json:247.
- The switch-table inputs (serve/env_switches.py's 1896 names including the new one; ENGINE_CHECKED; the SETTINGS.md
  row's placement between the persistent-kernels table and IQ4_NL).
- `cmake --build scratch/build-ds4-split --target ds4_iq_split_test` - up-to-date, rc 0 (the committed test and
  kernel sources match the built binary). No GPU code run, no engine, no nvidia-smi, no test module executed (the
  plan names none).
- git status clean; the diff touches no generated engine file, no path outside the repo, no secret.

The one thing the manager must decide: the plan's item-2 polarity inversion (REPORT §6.4). Everything else is
mergeable as it stands.