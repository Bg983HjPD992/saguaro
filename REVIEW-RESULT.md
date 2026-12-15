# REVIEW-RESULT - ds4-1214-bringup

**Verdict: MERGE-WITH-NITS.**

Reviewed `git diff 482bf006e05f4410fa4501245d7d1528f2b0156d..HEAD` read-only against PLAN-ds4-1214-bringup.md (plus its
12-14 22:00 UPDATE) and REPORT-ds4-1214-bringup.md. The diff is one commit (ef3d400ff3) adding REPORT-ds4-1214-bringup.md
(+767, the run's only tracked file); no code, no generated file, nothing else. The report is accurate where it matters:
every code reference I checked lands on the cited line (one wording NIT below), every pinned number matches the manifest
byte-for-byte, the generated config matches the setup writer's real output field-for-field, and the report's own
CPU-only smoke test re-runs PASS here. The plan's four items are answered as far as an inside-the-worktree run can answer
them - the 1214 GGUFs, the live 1017 config + llama-swap entry, the two AB logs and the drafter file are all outside the
worktree, and each gap is disclosed (§0) with the check handed to the manager by name. Two NITs, both report wording,
three INFOs; nothing owed before merge.

## 1. Scope, hygiene and the brief's checks

- **Diff scope**: `git log 482bf006e0..HEAD` = ef3d400ff3 alone; `git diff --name-only` = REPORT-ds4-1214-bringup.md
  alone; working tree clean. No source, no test, no doc, no config changed - so the brief's "behaviour with the feature
  OFF unchanged (byte-identical paths)", locks, threads, stdout interleaving and "generated file changed only via its
  source + generator" checks are vacuous here and were confirmed vacuous: serve/qfn_engine.py and serve/env_switches.py
  are untouched by the diff, and no code path was added, moved or gated.
- **Commit hygiene**: named-path commit of the report only (no `git add -A`); no Co-Authored-By / Claude-Session /
  Assisted-by lines in the commit or the file (grep clean); no secrets; the committed content carries no out-of-repo
  paths except the manager-facing instructions that mirror PLAN's own (/opt/llm/... model + config locations, §1.3,
  §2.5) - the raw generated config with its literal scratch paths stays untracked under scratch/ (verified:
  scratch/ds4-1214/install/saguaro-ds4.json is not tracked; the report renders it with `<install>` / `<models>`
  placeholders, REPORT:154-179). The force-add claim checks out: the shared info/exclude names
  REPORT-ds4-1214-bringup.md at line 1305 (PLAN-ds4-1214-bringup.md at 1304; both files untracked per the house rule).
- **Tests that exercise the change**: there is no code change; the run's own checks are its scratch artifacts. I re-ran
  the report's smoke test - `/opt/llm/saguaro/.venv/bin/python scratch/ds4-1214/smoke-dump.py` (CPU-only, stdlib,
  writes only under scratch/): **PASS, rc 0**, reproducing REPORT:379-386's claims line for line (GATES OK on the
  synthetic deepseek41 shard, engram types ['BF16','Q5_K'], the dflash drafter's 4 mtp.* tensors with Q8_0/MXFP4/BF16
  counts, the unknown-key listing, the chat-template DIFFERS verdict, exit 0). The plan names no test module and the
  report says so and runs none (REPORT:379) - consistent. No GPU, no engine, no nvidia-smi was run or needed.

## 2. Plan coverage, item by item

1. **Headers (step 1)**: the 1214 files are outside the worktree, so the report answers with the engine's full contract
   (REPORT §1.2) against the 1017 UD-IQ2_XXS pins the repo holds, plus the dump script for the box (Appendix A). I
   verified the contract against the code, line by line: the architecture refusal (tools/ds4/pack_gguf.py:455), the
   TYPES set (pack_gguf.py:37-45 - MXFP4 = ggml 39, MXFP8 = 67 and unsloth's 43, the 14 low-bit expert types, exactly
   the report's list), the name mappings (LAYER :117, GLOBAL :157, NEWER_KEYS :282-291 incl. the candidate-indexer and
   dspark_target_layer_ids spellings, HASH_TENSORS :292-293 with INT_TYPES I32/I64 :294, ple_to_engram :257,
   split_ple :323-327 incl. `per_layer_token_embd`), the geometry gates (src/ds4/ds4_packinfo.cpp:250 - head_dim 512,
   index_head_dim 128, k <= 8, hc_mult <= 8), the drafter rules (ds4_packinfo.cpp:262-263 block count by
   `mtp.N.attn.wq_a.*`, :266 + :271-273 the compress_ratios-past-the-layers load rule, :293-297 the markov-head BF16
   `vocab x markov_rank x 2` check, :305 the mtp experts through the same layer map), the reader type lists
   (ds4_packinfo.cpp:351-356 engram Q6_K/Q5_K/IQ4_NL/MXFP8/F8_E4M3, :360-363 embed BF16/Q8_0/Q4_K/Q5_K/Q6_K),
   write_engram's counts (pack_gguf.py:394-396 - multipliers = layers x ngram, primes = offsets = layers x
   (ngram-1) x heads), dspark_fill + DSPARK_V41_FLASH + V41_FLASH_TRUNK (pack_gguf.py:222-255 - the 5120/40/384 +
   noise-token gate and the 5/128799/256/128/3/[37,38,39] fallback, as stated), the unmapped-tensor refusal
   (pack_gguf.py:602-603) and the chat-template override (pack_gguf.py:674-676). The 1017 pins in §1.1 match
   tools/ds4/download_gguf.json:246-277 byte-for-byte (the six shard sizes, 300,475,464,795 total, table = shard 6,
   memory_gb 166, revision 8a6ec9cf118e..., the "about" text quoted exactly), and the setup's Engram rule is as
   described (saguaro.py's set_up_ds4: own_table trimmed unless present whole at the pinned size, saguaro.py:9335-9340
   region; ds4_own_table :8707, ds4_abl_engram_step :8745). The dump script's use of the pack's own reader is sound
   (Gguf.tensors is (name, typ, dims, off), pack_gguf.py:70; the smoke test exercises it end to end).
2. **The stock config (step 2)**: the plan's target (the saguaro-beta install's configs) is outside the worktree; the
   report produces the writer's real output through its own harness instead and says so (REPORT §2.1, §2.4's two data
   gaps, §2.5's stock command). Verified: the generated scratch/ds4-1214/install/saguaro-ds4.json matches REPORT:156-176
   field for field (placeholders aside) - `--tp 2` (the `min(2, gpus)` rule, saguaro.py:9179), `--max-context 262144`
   (ds4_recommended_context(60, 252, 166, 4, 1): spare 146 GB, DS4_KV_BYTES 1126 at saguaro.py:687, DS4_CONTEXTS up to
   DS4_RECOMMENDED_CONTEXT 262144 - 262144 re-computed by hand and confirmed; need 166 from the manifest via
   ds4_memory_gb :8657), `--vision off` (no tower in the fake pack; :9198-9201), `--dspark none` (the until-measured
   rule at :9202-9203, cited accurately), `--reserve-mib 512` (gpu_reserve_mib :1486-1500 - headless T4s are sm_75,
   not sm_6x, so 512), `--expert-profile` in the install state (ds4_state_profile :10914-10922; the seed refusal at
   40 x 384 - data/expert-profile-ds4.bin is 61440 B = 40 x 384 x 4, ds4_seed_profile :6067-6094), env
   SAGUARO_DS4_EP=1 + SAGUARO_DS4_EP_PAIRS=0:1,2:3 (ds4_ep_pairs :9142-9158; commit 6e8ca4a456 of 12-06 verified -
   "what mangonel ran by hand" carried since), SAGUARO_DS4_SLOT_DIR (:9243-9251), sampling 1.0/1.0 + effort high
   (MODEL_DEFAULTS["deepseek"], tools/maya_quants.py:44), model_name deepseek-v4.1-flash (saguaro.py:688) and
   installer.quant DeepSeek-V4.1-Flash-1017 (:609), the saguaro-ds4.json name rule (tools/config_names.py), port 8080,
   the run script (setup-stdout.txt's writer lines - 512 MiB reserve, EP pairing, slots, seeded profile - match
   REPORT:384-386). The carried/uncarried switch table (REPORT:187-200) checks out: `--ssd-cache auto` is HIP-only
   (saguaro.py:9223-9225), `--parallel` written only when given (:9185-9188; checklist §4's agent-count rule at
   docs/NEW-MODEL-CHECKLIST.md:63), the 1M-context hold honest (BENCHMARKS.md:30 says the live 1017 run was 1M). The
   mangonel shape matches the U2 report recovered from git history (51d7bff9ad^:REPORT-u2-setup-parity-mangonel.md -
   4x T4 sm_75 compute-only 15.0 GiB, 2x Xeon E5-2660 v2 AVX1, 252 GB RAM, verified) and docs/RELEASE-CHECKS.md:43;
   the U2 report's own DeepSeek row (`--tp 2`, `--max-context 262144`, `--vision off`, `--reserve-mib 512`, slots env)
   agrees with the generated config. The MI50 `MAYA_DS4_SLOT_KEEP` note checks out (fa5bc1bc62:docs/mi50/configs/
   maya-ds4-ista-iq1m-prod.json:37).
3. **The DSpark drafter (step 3 + UPDATE)**: the engine-side claims all verify. MXFP4 routed experts and Q8_0 dense are
   the engine's own formats (src/ds4/ds4_model.cu:4038's expert type list - MXFP4 + the 14 K/IQ types, exactly the
   report's list; the dense gate at :3787-3791). The pack reads type 39 (pack_gguf.py:37) and refuses any other
   architecture (:455), so the dflash file must stay in dspark/ and be converted - the drafter path is
   dspark.json + dspark.bin only (pack_gguf.py:606-609; tools/ds4/drafter_pack.py's formats verified: dspark.json
   {"from", "tensors", "config"} at :234, entries [name, dtype, offset, bytes, shape] at :225, ALIGN = 256 at :25,
   plain-then-experts order with each role's experts back to back "as the GGUF stacks them" at :197-205, mtp.* names
   at :194/:199 - REPORT §3.3's spec matches the code). The markov-head BF16 TP-head requirement (ds4_packinfo.cpp:293)
   and the geometry-fill rule (pack_gguf.py:235-255) are as §3.3 states. §3.1's corroboration checks out: the shared
   Maya drafter pin is 7,967,616,768 B (download_gguf.json:611) "FP4 experts as released, FP8 dense in Q8_0" - the same
   recipe at the same size as 1214's 7.98 GB file per PLAN-UPDATE. §2.4's fallback claim (a stock drafter step without
   a 1214 entry falls through to the 1017-era drafter) matches ds4_drafter_step's chain (saguaro.py:8441-8475). The
   drafter-folder question (open question 4) is accurate: the setup's default is the model folder's PARENT's dspark/
   (saguaro.py:9359 passes `d.parent / "dspark"`; ds4_pack_step's default and pack_gguf.py's own default both resolve
   `model.parent/dspark/` - :9058-9059, pack_gguf.py:607-608), so the manager's flat `<1214>/dspark/` needs the
   explicit `--drafter` (which the setup passes when it finds its own, :9360-9364) or the tweak/symlink. Q8_0 over
   BF16 and the licence hold are judgment calls, both disclosed (open question 3).
4. **The card test plan (step 4)**: every named tool exists and the claims match its code - tools/ds4/agent_bench.py
   (--agents / --trace / the engine's --parallel), tools/card_tests/lost_read.sh:2-3 (an interrupted ~100K read RESUMES
   with the engine's reuse), park.sh:7 (1K/30K/100K conversations, three times each), stall_gate.sh:9 (fails if any
   all-slot gap exceeds GATE_MS = 2 s), save_restore.py; `--pack-info` is real (src/ds4/ds4_packinfo.cpp:1); the
   checklist quotes are verbatim (docs/NEW-MODEL-CHECKLIST.md:17 for §1's gate, :63 for --parallel, :70 for the
   drafter licence). The bar figures verify: docs/BENCHMARKS.md:30 - "DeepSeek-V4.1-Flash-1017 GSQ-RCO IQ2_XS, 1M
   context, DSpark ... 21.1 tokens/s (17.9-21.6) ... 171 / 382" (v1.2.5-dev e4bd70e19, clocks locked), docs/SPEEDS.md:8
   agrees (21.1 / 382), and the 9070 XT row at docs/BENCHMARKS.md:47 (14.6 / 252 / 729, --ssd-cache auto) is correctly
   labelled a different machine. The two AB logs are indeed not in the tree (git ls-files logs/ empty; no tracked file
   names them) - see INFO-2.

## 3. Findings

**NIT-1 - REPORT:83-85, the dense-type sentence overstates the cited gate.** §1.2 says "dense matrices take
BF16/F16/F32/I32 plus the low-bit types but NOT MXFP4 (experts only, `ds4_model.cu:3787`)". The cited gate
(gguf_dense, ds4_model.cu:3788-3791, used by the dense-matrix path mat() at :3808-3811) takes **BF16, Q8_0, or the
low-bit K/IQ types** (gg_type_of's list minus MXFP4; F8_E4M3 has its own branch at :3808-3809) - no F16, no F32, and
no I32 anywhere in ds4_model.cu (F16/F32 appear only in other host-decode paths, e.g. the markov head at
:3990-4002). REPORT §3.2's phrasing ("BF16, Q8_0, or the low-bit types", REPORT:243-244) is the accurate one. No
action owed on the run's results - the dump script prints every dense type it finds and `--pack-info` is the real gate,
and 1017's UD-IQ2_XXS dense mix (Q5_K/Q6_K/Q8_0/BF16) sits inside the true set - but the contract sentence the manager
will gate 1214's header against should say BF16/Q8_0/low-bit, since an F16 or F32 dense tensor in 1214 would be
refused at the load and §1.2 as written would wrongly reassure.

**NIT-2 - REPORT:373-374, the artifact list groups setup-stdout.txt under install/.** §5 says "install/ (the generated
config + run script + setup-stdout.txt)", but the file sits at scratch/ds4-1214/setup-stdout.txt (the generator writes
`HERE / "setup-stdout.txt"`, REPORT:758; install/ holds saguaro-ds4.json, run-saguaro-ds4.sh and var/). Appendix B
(REPORT:677) states the locations correctly. Cosmetic.

**INFO-1 - the dump script's engram-type note is broader than the engine's check (conservative, no rc effect).**
dump-header.py flags any role containing ".engram." against the reader's type set (Appendix A's eg_types line), while
ds4_packinfo.cpp:351-356 type-checks only `.engram.embed.` tensors - so a BF16 `engram_kv` (as in the smoke model)
draws the "the reader takes Q6_K, Q5_K, ..." annotation. It never affects the exit code (the note is not added to the
refusal list) and errs toward over-flagging; confirmed in my re-run (rc 0 with the note shown). No action.

**INFO-2 - the AB-log "verified empty" claim holds, with one nuance.** REPORT:22-26 says the git-history pickaxe
searches for AB-ds4 / three-quants / gsq-vs-udq2kxl / udq2kxl came back empty. The logs themselves are nowhere in
tracked content (git ls-files logs/ empty, no tracked file matches the names, and a prior commit 78eb0fdc4c's own
message notes the AB-ds4 log as absent from the worktree); the searches are non-empty today only because the report's
own commit carries the strings. The claim was true when made and the conclusion (the parity bar falls back to
BENCHMARKS.md's row, disclosed) stands.

**INFO-3 - the config's 1017-era identity is disclosed, not hidden.** The generated config carries
installer.quant "DeepSeek-V4.1-Flash-1017" and model_name "deepseek-v4.1-flash" for 1214's files (the writer's family
constants, saguaro.py:609/:688) - REPORT:202-204 says exactly this and routes a 1214 model id to the manager (open
question 6). No action.

## 4. GPU tests owed to the manager (none created by this diff - report-only)

The diff changes no code, so nothing needs a card for the change itself. The report's own card-bound list (the plan's
items, restated for the manager): the header dump on the box (`scratch/ds4-1214/dump-header.py` per §1.3's command,
exit 0) and the sha256 comparison of the six 1214 shards against the 1017 UD-IQ2_XXS pins (open question 1); the
drafter GGUF dump once the download lands (§3.2); the drafter conversion (§3.3's spec) then the pack build
(`ds4_pack_step`) and `build/saguaro-ds4 --pack <pack> --pack-info` (§4.1 item 3); and the LOAD-BASED parity arms on
mangonel - 4 conversations decoding at 30K/100K/250K, a 64K+ read beside decodes (lost_read.sh), a displaced +
restored conversation (park.sh, save_restore.py, stall_gate.sh), a reloaded engine with all saved - against
docs/BENCHMARKS.md:30's bar (21.1 (17.9-21.6) decode, 171/382 prefill, 1M ctx, DSpark, clocks locked), with the
`--dspark on` vs `none` drafting arms (§4.2-§4.3).

## 5. Process

The plan's steps 1-4 produce no tracked files (every artifact is scratch/, git-ignored, the report carries their key
content - disclosed at REPORT:370-378), so the "commit after each numbered step" rule yields the run's single
named-path commit (ef3d400ff3, the report, force-added past the shared info/exclude that names it at line 1305 - the
house way, verified); the commit message carries no attribution lines. No GPU, no engine, no nvidia-smi was run or
needed; nothing outside the worktree was read, listed or written; this review ran one CPU-only script (the report's own
smoke test, under scratch/) and no repo test module (the plan names none). REVIEW-RESULT.md is the only file this
review wrote and commits it named-path (force-added past the shared info/exclude that names it at line 42, the house
way); no cd, no git stash, no git add -A, no sub-agents, no questions asked.