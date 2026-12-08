# REPORT-port-basalt-glm-kv-int8

Task: port basalt PR 1556 (`--kv int8` for GLM 5.3 Flash - the sparse layers' latent rows as int8 instead of
wide floats) onto our tree, per PLAN-port-basalt-glm-kv-int8.md and item 5 of REPORT-up-basalt-1207.md.

**Verdict: ALREADY-HAVE. Nothing to port, nothing changed.** The feature basalt's PR 1556 adds - an int8 KV
cache for GLM 5.3 Flash's sparse (MLA/DSA) layers, behind a switch that defaults off, covering the drafter's
latent rows too, refusing cross-format restores of parked conversations - is fully present in our tree at the
base (ec20e9978, saguaro/dev), with a more mature implementation and measured acceptance than the PR. The
basalt report's claim "our ds4/GLM has none" is wrong for the engine that runs GLM 5.3 Flash: it is true of
the DeepSeek-V4.1 engine (src/ds4), but GLM 5.3 Flash runs the GLM path (src/core + src/program/generate.cpp),
which has had `--kv int8` since long before 12-07 (it is documented in docs/SETTINGS.md at the base and was
measured on a V100).

## What the PR does, and where each piece already lives here

| basalt PR 1556 piece | our tree (base ec20e9978) |
|---|---|
| `--kv fp32\|int8`, default fp32 ("nothing changes unless you ask") | `--kv int8` in a GLM config's args sets `SAGUARO_GLM_KV_INT8=1`: src/program/generate.cpp:6051-6052; default off: src/core/glm_model.cu:3842-3843 (`lat_q8_ = fast_mode_ && g_.kv_lora % 32 == 0 && getenv("SAGUARO_GLM_KV_INT8") ...`); documented docs/SETTINGS.md:193. (Our non-int8 default is FP16 latent rows on the fast path, F32 on the reference path - already half of basalt's fp32; glm_model.cu:3840-3853.) |
| int8 codes with a scale per 32 values, 528 B a row (UE8M0 byte) | INT8 records of `lat8_rec_bytes(kv_lora)` = kv_lora + kv_lora/16 bytes: 512 codes then one **FP16** scale per 32 values, 544 B a position and layer: include/maya/kernels/glm_fast.hpp:268, include/maya/kernels/glmd_fast.hpp:23-25, include/maya/core/glm_model.hpp:726-728; read path src/kernels/cuda/glm_lat8.cuh; sized at load glm_model.cu:3849-3853 ("latent cache INT8 (544 bytes a position and layer)" line at :3852). Same 32-value grouping as the PR; FP16 scale instead of a power-of-two byte - our format was the one measured on cards (below), the PR's was not. |
| the drafter's own latent rows quantized too | the NextN/MTP block's cache carries the switch: src/core/glm_mtp.cu:425 and src/core/glm_mtp_rows.cu:916 (`d.lat_q8 = lat_q8_`); drafter latent sized as INT8 at glm_model.cu:3861-3863 |
| KDA recurrent state, conv window and the indexer's pooled keys stay fp32 | only the latent cache narrows: the state/conv/pool runs stay floats in the save layout (src/core/glm_fast_path.cu:9922-9946 `slot_dsa_runs` - `lat_pp` narrows, `run` does not) and docs/SETTINGS.md:193 says "the attention's latent cache in INT8" |
| a parked conversation carries its row format (2 fp32, 3 int8); the other mode refuses it | our slot save/restore sizes every latent run from the live model's `lat_q8_` (glm_fast_path.cu:9930-9933) and `slot_load` proves every saved run's size against the layout it would read into, refusing with "the slot's layout differs from this model's" (glm_fast_path.cu:10814-10824; the file overload likewise at :10549). INT8 (136 floats/pos/layer), FP16 (256) and F32 (512) can never coincide, so a slot saved under one mode is refused by the others - the PR's protection by run sizes instead of a format byte |
| parity: `mla_sparse_parity` int8 vs double reference and vs the fp32 kernel | three tests already cover it: tests/glm_lat8_test.cu (every code x every finite FP16 scale, the FP16 read bit for bit, incl. the AMD unsigned-zero variants; CMakeLists.txt:787-790), tests/glm_rows_attn_test.cu (the batched rows path bit-for-bit per row, "FP16 and INT8 latents", docs/SETTINGS.md:128; CMakeLists.txt:780-783), src/kernels/glm_kv_stream_parity.cpp (streamed vs resident cache bitwise, "FP16 rows and INT8 records"; CMakeLists.txt:1905-1908) |
| quality gate before anyone enables it | already run and documented: docs/SETTINGS.md:193 - one V100, 128K context, state 1.78 -> 1.13 GB (+84 expert slots), "no measurable quality change (KL against FP16 within FP16's own run-to-run spread)", prompts within ~2% of FP16's speed on two V100s. That is the same kind of G-C-style acceptance the basalt report said a port would owe |
| (composition with KV streaming - the PR's caveat about our kv_streaming) | the streamed cache holds the INT8 records: glm_model.cu:976 (`K->row_bytes = lat_q8_ ? lat8_rec_bytes : kv_lora * 2`), include/maya/kernels/glm_kv_stream.hpp:5, and glm_kv_stream_parity covers INT8 records |

Where the PR would go beyond ours: nowhere found. The PR is one commit (7b7f7619, unmerged - closed) against
basalt's glm5next model dir, which does not exist here; every behavior it adds has an equivalent here, and ours
additionally covers the batched-rows path, the elastic/multi-GPU layouts (glm_multi.cu:743, :1151), the
window/decode path (glm_window.cu), the batched decode kernels (glm_rows.cu:549, :668, :703) and HIP's
signed-zero quirks (glm_lat8.cuh's `MAYA_LAT8_UNSIGNED_ZEROS`).

## What changed

Nothing. No file in the tree was edited; no build was run (this box has no CUDA/HIP toolchain, and with no
code change there is nothing to build). No GPU was touched. serve/qfn_engine.py untouched (nothing owed to
tools/saguaro/extract_qfn_engine.py). The version stays at the base (nothing lands, so no 1.3.6 bump is owed
by this task).

Files created (untracked, scratch/ is gitignored):
- scratch/REPORT-up-basalt-1207.md - the cited report, copied out of git history (`git show
  saguaro/q1-up-basalt-1207:REPORT-up-basalt-1207.md`) as the plan asked; item 5 at its lines 187-196.
- scratch/pr1556.diff - the PR's full diff (1003 lines), read with `gh pr diff 1556 --repo jesdga95/basalt`.
  Disclosure: the brief says everything needed is in the worktree; the PR's content was not (no basalt clone
  here, the upstream report's clone lived in another worktree), so it was fetched read-only from GitHub with
  gh. No path outside the worktree was read, listed or written.
- scratch/port-basalt-glm-kv-int8/run.sh - the manager's card script: builds and runs the three GPU test
  targets above (quiet, nice -n 19) and outlines the on-server `--kv int8` acceptance run.

## Tests run and their results

None, none owed: no code changed, and the plan names no test module (the report's item names the gate a port
would owe - "G-C-style int8-KV acceptance gate + parity + quality run" - and that gate is already recorded in
docs/SETTINGS.md:193 from the earlier card work). What ran was read-only inspection: git log/show/grep over
this tree and the q1-up-basalt-1207 branch's report, and the gh reads of PR 1556 (body, commit, file list,
diff).

## GPU list for the manager

All of these re-verify the EXISTING feature (no new code); bash scratch/port-basalt-glm-kv-int8/run.sh does
the first three:
1. `glm_lat8_test` (tests/glm_lat8_test.cu) - the INT8 record's FP16 reads, every code x every finite scale.
2. `glm_rows_attn_test` (tests/glm_rows_attn_test.cu) - the batched decode rows, FP16 and INT8 latents.
3. `glm_kv_stream_parity --selftest` (src/kernels/glm_kv_stream_parity.cpp) - streamed vs resident cache,
   INT8 records included.
4. On-server acceptance with `"--kv" "int8"` in the GLM config's args (optional; the load line
   "latent cache INT8 (544 bytes a position and layer)" confirms the switch): tools/check_glm_conversations.py
   against a resident server, answers compared with the same run without the switch.

## Open questions

1. The basalt report's item 5 premise ("our ds4/GLM has none") is inaccurate for the GLM engine - worth
   correcting wherever that top-10 list is consumed, so the slot is not re-picked. (The DeepSeek-V4.1 engine
   in src/ds4 indeed has no int8 KV; that would be a different, unclaimed task.)
2. If the manager still wants basalt's exact row format (UE8M0 scale byte, 528 B vs our 544 B - 3% of the
   cache), that is a numerics change to an already-accepted format and would owe the full acceptance gate
   again; not recommended, and not done.
3. The GLM row of serve/models.py's Models-page settings has no `kv` key (the switch is set through the
   config's "args", as docs/SETTINGS.md:193 documents). Exposing it on the page is a UI decision, out of this
   task's scope.

No attribution was taken (nothing ported), so no NOTICE credit is owed. The PLAN's "commit after each
numbered step" produced one commit: this report (added with -f past the info/exclude REPORT-*.md rule, the
house way; the plan's own lines say never commit REPORT/PLAN files, the run brief says commit the report -
the brief wins, and the report is the only thing committed).