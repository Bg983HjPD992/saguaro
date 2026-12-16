# REPORT-ds4-decode-once-experts.md - QFN's staged / decode-once expert family ported to DS4 decode (SAGUARO_DS4_KQ_SPLIT): the enumeration, the switch, the parity test, and the card A/B owed to the manager

Plan: PLAN-ds4-decode-once-experts.md (base aaf9e5805a, int-1310d). Three commits carry the work: 994aacad59 (the
enumeration, item 1), 8a181a0843 (the switch and its docs, item 2) and 198bc8b259 (the GPU parity test, item 3);
this report is item 4 (the card A/B list) and is force-added past the shared info/exclude that names REPORT-*.md,
the house way. 7 files, +574 lines, no deletions. No GPU, no engine, no card time: every check here is off-card (the
compiles, the full maya-ds4 production build, the switch-table checks). No sub-agents, no questions asked, relative
paths only, no cd, no git stash, no git add -A, no pkill/pgrep -f; scratch files and command output under scratch/
(the build tree scratch/build-ds4-split/, the pinned-clone scratch/llama.cpp/, the logs - never committed).

## 1. What changed

### src/ds4/ds4_iq.cu (+85 lines; 994aacad59 the enumeration, 8a181a0843 the switch)

The enumeration (item 1, above gate_up_kernel - the family's home) records what the plan's task 1 asked for, with
the QFN reference quoted as the plan names it (engines/qfn/src/kernels/cuda/iq_kernels.cu's SAGUARO_KQ_SPLIT -
"experts decoded once per window, not once per entry", nv_defaults.cpp's sm_75 / sm_86 tables setting it =1 at :49,
:97 - and SAGUARO_KQL's staged rows). The finding, with the citations:

- **The window path is already decode-once.** T > 1 (a draft's verify, --parallel's conversations together, the
  helper's / EP's share - ds4_model.cu:18027-18056, :18568-18597): moe_win_group groups the window's T * 8 picks by
  expert (glm_fast.cu:7250-7279, "a verify window's experts, each once"), win_experts hands the groups to gate_up /
  down with ne_max = T (ds4_gguf.cu:2085, :2089), and gu_ne / dn_ne pick NE = 4 / 8 / 16 >= T >= a group's entries,
  so the chunk loop (mm += NE) runs exactly once a group and each weight sub-block is decoded once - the Sub's
  pg.get / pd.get sit outside the entry loop's sub_dot calls (ds4_iq.cu's gate_up_kernel / down_kernel). The
  contract is the tree's own: ds4_model.cu:18015-18017, "each read once for its tokens, every token's sum the
  per-token kernels' bit for bit (WinArgs' contract; the load check compares the two)".
- **The host-routed decode is already decode-once.** A layer's experts not all held by this GPU
  (ds4_model.cu:28400-28475): the window's picks are grouped by expert (per[], :28420) and one MvJob per expert per
  role carries all its rows as columns (vn[i] through job()'s ncol, :28465-28473, :20506; mv() caps ncol at 16);
  mv_kernel decodes each weight row once (decode<T> outside the column loop) across them.
- **The per-entry shape survives in two places, neither a window re-decode:** the T = 1 token path (solo decode -
  moe_token_path's default, ds4_model.cu:2250; moe_gate_up / moe_down, ds4_gguf.cu:1988, :2023, ne_max = 1) - one
  entry an expert, nothing within a call to share - and the chunk loop itself, which re-decodes a group's weights
  per NE entries but is unreachable: win_experts refuses T > kMaxEnt (ds4_gguf.cu:2045; kMaxEnt = 16 at :46) and
  kWin = 16 (ds4_kernels.cuh:22), so NE >= T >= a group's entries always.

So DS4 ships QFN's decode-once side unconditionally - the i-quants' shape (iq_kernels.cu:883-885, "They are never
split_off"), for every type the family covers, the K-quants' switch included - and the per-entry kernels below are
the token path's. The plan's premise (a window's rows re-decoding the same expert block per entry) does not hold in
this tree; a second decode-once kernel would duplicate the shipped dispatch, so item 2 ports the family's switch
instead - the per-entry baseline, for the card A/B that measures what the batching buys.

The switch (item 2): `kq_split_pin<T>()` - the plan's four types (IQ2_XXS, IQ2_XS, Q2_K, IQ3_XXS - the 1214
UD-IQ2_XXS pack's expert list, tools/ds4/download_gguf.json:247, less the IQ1_S / IQ2_S the plan's list does not
name) - pins the window path to `gate_up_kernel<T, 1>` / `down_kernel<T, 1>`, the same instantiations the T = 1
token path runs, in gu_ne / dn_ne (the pin counts itself into kq_split_taken(), one first-pin stderr line - the
q6k_mmv_note pattern). The bits are the per-entry kernel's by construction: every entry's accumulator chain is
independent of NE (the same sub_dot, the same fma_no_contract chain, the same lanes_sum), and the tree's WinArgs
contract says the window's sums are the per-token kernels' bit for bit. The reading is QFN's kq_split_on's
(iq_kernels.cu:875, `v[0] == '1'`): **unset or =1 keeps the shipped decode-once dispatch byte-identical** (the
clean build's A/B arm), **=0 pins** the per-entry baseline. The polarity inverts QFN's flag because DeepSeek's
family ships the split side by default - QFN needed nv_defaults.cpp's tables to turn it on, DS4 needs no table to
keep it. The token path (ne_max already 1), the prompt sets and the host-routed jobs are never touched; the pack's
IQ1_S / IQ2_S keep the shipped dispatch (the plan's list is the four; extending is a one-line constexpr edit).

### src/ds4/ds4_iq.cuh (+13 lines; 8a181a0843)

The hooks after the q6k_mmv trio's: `kq_split_enabled()` (the switch's state for one of the pinned types),
`set_kq_split(1 / 0 / -1)` (the tests' override over the environment - the set_q6k_mmv / set_persist pattern),
`kq_split_taken()` (the launches the pin took since process start - the card test's witness).

### tests/ds4_iq_split_test.cu (new, 455 lines; 198bc8b259; built by name, NOT run here)

The GPU parity test (item 3, the iq_multi_parity KQL arm's shape): a decode window of 8 tokens x 4 picks = 32
entries in 4 groups of 12 / 9 / 7 / 4 (the window's e = t * 8 + i with the picks on slots 0..3, entry e's input
row e >> 3 - 8 q8 x rows; the group sizes a window's router spreads over 4 experts, straddling the NE steps), one
expert a group, the four gated types at (512, 256), IQ2_XXS also at (5120, 2304), the DS4 shape; one gate_up /
down call serving the whole window, as the engine's. The shipped dispatch (set_kq_split(-1)) then the pinned arm
(set_kq_split(0)); the down's input the shipped arm's own h q8-quantized per 32 on both arms. Three checks:

1. the pin's launches counted - kq_split_taken +2 per pinned pair (gate_up + down), 0 per shipped pair;
2. the bits - the pinned arm's h / part equal the shipped arm's, every value (the switch changes the launches,
   never the answers);
3. the shipped dispatch's sums against a host double reference of the same real sums - the weights decoded through
   the kernels' own decode_values (ggml's dequantize_row_* values, pinned bit for bit by ds4_iq_host_test), times
   the dequantized q8 activations, gate / up through the limit-0 SwiGLU's reference, down direct, every entry,
   three rows each of h and part - within 1e-2 T_g T_u + 1e-6 (|S_h| + 1) gate / up and 1e-3 T down (the sibling
   branch's ds4_iq_mma_test's bounds).

Skips clean without a device. CMake registration after ds4_q6k_mmv_bench (EXCLUDE_FROM_ALL, MAYA_DS4_IQ_ONLY, the
gpu runtime target - the sibling's ds4_iq_mma_test's block's shape) with maya_kernels_cpu linked for ggml's
reference values (its PUBLIC ggml link, as ds4_gguf_test's).

### docs/SETTINGS.md, serve/env_switches.py, tools/test_settings_doc.py (8a181a0843)

docs/SETTINGS.md: the new section "DeepSeek: the decode experts' per-entry baseline (SAGUARO_DS4_KQ_SPLIT)"
between the persistent-kernels table and IQ4_NL (the sibling branch's spot) with the row - the switch's meaning,
the pin's types, the bits' guarantee, the witness, and the clean build's arm. serve/env_switches.py regenerated
(1896 switches - the scan sees the literal getenv in ds4_iq.cu, as it saw the sibling's two).
tools/test_settings_doc.py: the name joins ENGINE_CHECKED (the engine reads it, the doc carries it).

## 2. The design, against the plan

The plan's four items, mapped:

- **Item 1** (read the path, list where a window re-decodes per entry) -> 994aacad59, the enumeration above
  gate_up_kernel. The honest finding: nowhere - the grouped window path and the host-routed path already decode
  each expert's blocks once per window (cited above); the per-entry shape is the T = 1 token path's, and the chunk
  loop is unreachable (kMaxEnt = kWin = 16, NE >= T). The plan's premise was written from QFN's side, where the
  per-entry native kernels were the default and KQ_SPLIT=1 reached the multi kernels; DeepSeek's kernels shipped the
  multi shape (NE batching, the template's own structure) from the start.
- **Item 2** (port the decode-once structure behind SAGUARO_DS4_KQ_SPLIT=1, default off, bitwise the per-entry
  kernel) -> 8a181a0843. The port is the family's switch, not a second kernel: a decode-once kernel would
  duplicate the shipped dispatch exactly (same kernels, same bits - the A/B would measure noise), so the switch
  gates the family's other side - =0 pins the per-entry baseline (gate_up_kernel<T, 1> / down_kernel<T, 1>, bitwise
  the shipped dispatch by construction and by the tree's WinArgs contract), unset / =1 keeps the shipped
  decode-once dispatch byte-identical (the plan's "default off" - the flag is unset by default, and what it gates
  is the baseline, because the decode-once side is DeepSeek's shipped default, not an opt-in as in QFN). The
  four types are the plan's list; the pin never touches the token path, the prompt sets or the host-routed jobs.
- **Item 3** (CPU/GPU parity test like iq_multi_parity's KQL arms) -> 198bc8b259, tests/ds4_iq_split_test.cu: the
  arms' bits equal (check 2 - the switch's whole claim), the shipped dispatch against a host double reference
  through the kernels' own decode_values (check 3 - iq_multi_parity's shape), the pin's launches counted (check 1 -
  the q6k_mmv_taken / sm75_mma_taken witness). Built by name, not run (no GPU here). The CPU-side piece: the
  switch's arithmetic is the existing kernels' - there is no new arithmetic to pin on the host (the sibling
  branch's CPU test pinned new mma arithmetic; this branch adds none), so the host pins are the switch-table
  checks (§3) and ds4_iq_host_test's decode_values pin (unchanged, not re-run - the plan names no module and the
  change cannot reach the host path: ds4_iq_cpu.cpp is untouched).
- **Item 4** (list the card A/B for the manager) -> §4 below.

The switch's reading inverts QFN's flag's polarity (=1 is QFN's decode-once side; here =1 is the shipped default
spelled, and =0 is the new baseline). The inversion is forced by the enumeration: DeepSeek's family ships the split
side unconditionally, so "default off" cannot mean "per-entry by default" without regressing the shipped path.
docs/SETTINGS.md's row and the code's comment say so plainly.

## 3. Tests run off-card, and their results

- ds4_iq.cu compiles clean both forms (nvcc 13.1, sm_75, direct: engine and MAYA_DS4_IQ_ONLY - rc 0, zero
  warnings; scratch/obj/step2.log, step2_iqonly.log).
- The full maya-ds4 production build (scratch/build-ds4-split, nvcc 13.1, sm_75, MAYA_GGML_DIR the shallow clone
  of the pinned 3cf03257f - the int-1310d's way for the worktree's missing third_party/llama.cpp): saguaro-ds4
  linked, rc 0 (scratch/build-ds4.log for step 1's tree, build-ds4-step2.log for step 2's - the 48 warning lines
  the pre-existing baseline, exl3 / weights / glm_fast, zero in the changed files).
- ds4_iq_split_test builds and links (scratch/build-test.log, rc 0, no warnings) - NOT run (no GPU; the manager's
  card check, §4).
- gen_env_switch_table --check rc 0; tools/test_settings_doc.py 5 OK; tools/test_repeatable_switches.py 5 OK (the
  name sits in src/ds4, not engines/qfn - no entry owed); serve/test_legacy_env_warn 13 OK (the venv's python).
- Not run (the plan names no module; the change cannot reach them): ds4_iq_host_test, ds4_gguf_test, the ctests -
  ds4_iq_cpu.cpp and the CPU lane are untouched by this branch.

## 4. The manager's card A/B (the plan's item 4: solo / 2 / 4 chats, clean build)

The box: 4x T4 (ref/TOPOLOGY.md) - respect the card roles (CUDA0 stays vacated for the engine; the helper's card
keeps its role). Build with the production cmake line (nvcc 13.1, sm_75) first - §5 item 1 - then, in order:

1. `ctest -R "ds4_iq_host_test"` (CPU; runs anywhere, but on the box once - the decode_values pin the test's
   reference rests on).
2. `ds4_iq_split_test` (built by name), then run it on a T4: expect five "ok" lines (the four gated types at
   (512, 256), IQ2_XXS also at (5120, 2304)) - taken +2, the arms' bits equal (0 of N differ), the reference
   within the bounds - and the proof it ran, the one-shot stderr line `saguaro ds4: KQ split pinned off
   (SAGUARO_DS4_KQ_SPLIT=0): the window's experts take the per-entry kernels ...`. It skips itself without a
   device (rc 0, one line).
3. The `ds4_gguf_test` suite with the switch on (`SAGUARO_DS4_KQ_SPLIT=0`): the window / token / moe kernels'
   other checks - the answers must not move (the pin is bitwise the shipped dispatch; ds4_iq_split_test's check 2
   is the direct proof, the suite is the surrounding net). With the switch unset the tree must behave exactly as
   before: the pin's first check is the environment's and the dispatch is untouched.
4. The engine A/B, the plan's grid - the clean build, three chat counts, both arms. Two arms of the UD-IQ2_XXS DS4
   config, identical but for `SAGUARO_DS4_KQ_SPLIT: "0"` in the pinned arm's config env (applied at start, before
   graph capture): **solo (1 chat)**, **2 chats**, **4 chats** - with drafting on (the DSpark window is the
   pin's main path: T > 1 groups). Per arm: decode tok/s, host watts (the 70 W cap; joules/token decides long
   reads), and the pinned arm's stderr line as the witness the pin fired. The expected finding: the pinned arm is
   slower where the windows' groups are large (the decode-once batching is what it gives up - the whole point of
   the measurement), and equal where the groups are single-entry (NE = 1 either way; solo chat's token path is
   untouched by the switch, so the solo arm's two arms should match within noise - a mismatch there is a bug, not
   a measurement). Whether the batching is worth its registers on the T4 is this measurement, not this tree's
   claim - the enumeration (§1) says the batching is the shipped default, and the A/B is what admits or retires
   it per card.
5. The witness caveat: the pin fires only for the four gated types' window groups with ne > 1 - if the real
   windows' groups stay single-entry (a sparse router over many experts), the pinned arm matches the clean arm
   everywhere and the stderr line never appears; that is a valid A/B result (the batching is inert at those
   group sizes), not a failure. Check the pinned arm's stderr line first; if it never fires, the group sizes are
   the finding.

## 5. The GPU tests owed beyond the card load

1. The full nvcc 13.1 sm_75 build is done here (clean) - but the engine has never RUN here (no-GPU rule): the
   manager's first engine run is the witness.
2. `ds4_iq_split_test` on a T4 (§4 item 2) - written, compiled, not run. Its check 2 (the arms' bits equal) is
   the switch's whole claim on the card; check 3's bounds would catch any arithmetic drift between the arms.
3. The `ds4_gguf_test` suite with the switch on (§4 item 3), and the default suite with it unset - both
   directions.
4. The persistent-grid mix on an 8.x card: SAGUARO_DS4_IQ_PERSIST defaults on for compute capability 8.0 and up
   (IQ1_S / IQ1_M / IQ2_S), so a T4 (7.5) runs the full grids only; the pin's NE = 1 launches take the persistent
   variants too where those are on (the persistent kernel is the plain variant's form - same bits, the header's
   contract), compiled, never run on an 8.x card here.
5. Graph capture: a captured window keeps the kernels it captured - the config's env sets the switch before
   capture (fine); the pin's one-shot stderr line reports the first fire, so a captured run says so.

## 6. Open questions

1. The plan's premise (item 1's finding): whether any DS4 decode shape re-decodes an expert block per entry was
   tested and answered no - the grouped window path and the host-routed path both batch (cited, §1). If the plan
   was written against an older tree (or against QFN's shape assumed for DS4), the enumeration is the record; the
   switch's =0 arm is the closest thing to the "before" the plan imagined, and the A/B measures the batching's
   worth against it.
2. The pin's type scope: the plan names IQ2_XXS / IQ2_XS / Q2_K / IQ3; the pack also carries IQ1_S and IQ2_S
   (download_gguf.json:247), which keep the shipped dispatch (IQ1_S takes the persistent / RP variant path,
   launch_gu's IQ1_S branch - the pin would interact with RP = 4 there). Extending the pin to them is a
   one-line constexpr edit in kq_split_pin<T>() if the A/B wants the whole pack measured.
3. The PAIR interaction: for IQ2_XXS (and IQ3_XXS at NE == 1), launch_gu's PAIR form (2 rows a warp, RW 1's bits
   - ds4_iq.cu's PAIR comment) fires at NE = 1, so the pinned arm runs IQ2_XXS / IQ3_XXS windows through PAIR -
   the same shape the T = 1 token path runs for those types (bitwise RW 1's, by the form's contract). The A/B
   therefore measures "decode-once batching" against "per-entry + PAIR where PAIR fires" - the per-entry shape as
   the tree actually runs it. If the manager wants the batching measured against per-entry without PAIR, that is
   a separate A/B (SAGUARO_IQ_GU_PAIR=0 beside SAGUARO_DS4_KQ_SPLIT=0).
4. The polarity: =0 pins, unset / =1 ships - inverted from QFN's flag (=1 turns the split on) because DeepSeek's
   family ships the split side by default. If the manager prefers QFN's polarity (a table that turns the
   baseline on per card, as nv_defaults.cpp does for QFN's K-quants), the reading is a one-line edit in
   kq_split_pin<T>() and the docs' row follows.
5. The CHANGELOG: owed at integration with the A/B's measured numbers (the sibling branch's convention - the
   figures are the card run's, not this tree's).