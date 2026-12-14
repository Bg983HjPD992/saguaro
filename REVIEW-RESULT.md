VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - plan-adaptive-residency (the basalt #2544 "adaptive RAM expert residency" design read)

Reviewed `git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` (one commit 1084617347, one file:
REPORT-plan-adaptive-residency.md +526; no code, no build file, no generated file, no test touched)
read-only against PLAN-plan-adaptive-residency.md and REPORT-plan-adaptive-residency.md. The base is the
int-1310a review tip (bb4060d8ad IS the commit that landed the int-1310a REVIEW-RESULT this file replaces),
matching the report's "the review tip of the integration this plan follows" (REPORT:4). The plan is DESIGN
ONLY, NO CODE, and the diff is exactly that: one design report, nothing else - "Commit only the REPORT"
(PLAN:12-13) honoured to the letter (PLAN itself left uncommitted per house convention - it is ignored at
info/exclude:1268, untracked; scratch/ gitignored at .gitignore:22 and uncommitted).

**Plan conformance - every required element present and checked.** What upstream does (REPORT §1), what we
already have with file:line (§2), the design for us - files, switches, and the fit to the one shared decode
step (§3, §3.4), risks (§4), expected gain on T4 x4 / P40 / RX 9070 XT / Metal at 1-2 chats with agent
workloads (§5), cost in hours (§6), and the card test that would prove it (§7) - all present, in the plan's
order, scoped to the FIRST excerpt item only (the #2544 entry at scratch/prev-up-sweep-1213b.md:366-370,
verified: line 366 is the entry the plan quotes verbatim, line 649 the sweep's own OQ6 the report answers).

**Source recovery verified the house way.** The cited report sits outside the worktree
(/data/llm/saguaro-q1-up-sweep-1213b/ - named only to disclose it was NOT read, by the coder or by this
review); the recovery scratch/prev-up-sweep-1213b.md is byte-identical to `git show
71f05ad696:REPORT-up-sweep-1213b.md` (diff clean), 658 lines as claimed. The upstream PR was read via
`gh api` as the plan directs; the full diff is at scratch/pr2544.diff, 806 lines as claimed, and its content
matches the report's §1 mechanism description point for point: block = 256 MiB (pr2544.diff:63),
`can_finish_chunk`'s three bounds - free < hard, >= hard/2, held >= hard - free, elapsed < 4000 ms (:64-65),
`next_boundary` never splitting a blob (:69), `retreat` with one block of hysteresis (:74-75), `growth` (:80),
`detach` invalidating current owners (:88), `shed_top_up`'s drain-first contract (:36), `wants_ram_ticks` /
`maintain_ram` virtuals (:102-103), `resident_boundary` at the chunk hook (:116, :415, :428),
`ram_guard_refresh` (:129, :498), per-region `cudaHostAlloc(Mapped|Portable)` (:228), the 1 GiB top-up margin
cap (:300), engine-thread-only `retreat_resident` with the eligibility gates - no stages, no peer, no
vram-elastic, `batch <= 1` (:365, :482, :561, :609) - the 1 s / 3 s cooldown at the 2 GiB threshold (:529-530),
and `test_resident_retreat`'s arithmetic + roundtrip (:736, :750, :803). The "opt-in through the existing
resident mode, no numerics change" framing holds against the diff.

**Citations re-opened at this HEAD (~70, spot-checked across every section).** All accurate unless listed
below: the deferral comment expert_cache.hpp:173 and the family cites :3-7/:58-74/:82-95/:133-167/:184-203
(incl. the 2.97 % figure); ram_giveback_policy.hpp's give-way order and `give_was_answered` (:50-60);
host_pressure.hpp:1-25/:47-56 (the 10.0 / 2 GiB / 256-page / 30 s bars); the repin worker's full API
(expert_source.cpp:3809/:3892/:3910/:3917/:3959, joined at :1560, trims at :3623-3624, re-register at
:3754/:3879); the bl31 floor (`resident_base_bytes`, expert_source.hpp:783-789) and stage-4's "never the
experts the setup ranked resident" (generate.cpp:23541-23545); the lock-free read path
(expert_source.cpp:247 `cache_complement_blob_or_fallback`, :2159 `blob_stable`, :5136 `prefetch`); the
ReadPause record (prefill.hpp:404-431, `stop_at_chunk` at :433) and the read's quiet guards staying set
across it (generate.cpp:23239-23240, cleared :23271-23272); the K/V-grow relief as the only mid-read
release (:8243, :17468); the idle loop's 1 s `in_cv` wait with the four ticks (generate.cpp:24241-24264);
the calm take-back ask and the "stall 2676 ms: park tick" / 587-expert / 1.15 GiB history (:23700-23721,
:23707-23710); the give-way's wiring and log line (:12711-12742, :23734-23775, :23766); `gb_fake`
(:23470-23472, :23690-23691); `park_pinned_mib` / `own_pinned` (:23632-23633, :23667); the 1 Hz monitor and
its INFO line (:15926-15985, :15932/:15983); the adaptive tier's knobs, rounds and the "Not bit-exact run to
run" disclosure (:966-976, :1005, :14817, :14963-14977, :30031, :30121); `SAGUARO_PARK_FREE_MIB`'s
min(16 GiB, RAM/8) arithmetic (:1253, :12728-12733); `SAGUARO_REPIN_STEP_MIB` 64 MiB
(ram_giveback_policy.hpp:91, expert_source.hpp:1315); `SAGUARO_EXPERT_TIER_TAKE_S` 10 s (:12742); the Metal
pressure_tick's warn 1.5 GB / critical half / 2 s / 10 s / between-windows-only shape
(window.cpp:235-237, :3295-3335, constants at :3314-3315); the serve surfaces (server.py:6724-6731,
test_park_budget.py:94-97, qfn_engine.py:1191's generic INFO parse); the docs (SETTINGS.md:2369/:2402,
BENCHMARKS.md:27/:33-34/:36-40/:43/:52 - the 45.4/25.6/20.6 T4 rows, the P40 rows, the 94K/28-minute read,
the 31 GB/70.0 community box; AMD_SAGARO.md:14 - "mortar's RX 9070 XT serves UD-Q4_K_XL at 1M";
CHANGELOG.md:111/:1330); CMakeLists.txt:233-235 (giveback_policy_test). The two proposed switches
(`SAGUARO_RAM_BOUNDARY_RETREAT`, `SAGUARO_EXPERT_TIER_TOPUP_GIB`) exist nowhere in the tree - the design-only
claim holds. Every test module §7 item 1 names for an implementation exists: giveback_policy_test
(engines/qfn/src/core/), host_pressure_test, take_back_test, file_expert_source_test
(engines/qfn/tests/core/ + tests/core/), tools/test_repeatable_switches.py, tools/test_settings_doc.py,
tools/gen_env_switch_table.py, serve/test_park_budget.py; stall_gate.sh and the elastic-idle family
(idle_reclaim.hpp / slot_idle.hpp under include/strata/program/, idle_reclaim_test.cpp) likewise.

**Brief checklist.** Correctness: no code, nothing to be wrong - the design itself is internally consistent
and builds only on machinery verified above; its gaps G1-G6 match what the tree actually lacks (the tier IS
capped at `tier_target_bytes`, expert_source.hpp:951; the give-way DOES wait for full quiet; the relief DOES
refuse an unregistered whole arena, expert_source.cpp:3571). Feature-OFF unchanged: vacuously - the tree is
byte-identical apart from the report. Locks/threads/stdout: no new surface; the design's single-ask-source /
single-worker topology (§3.1, §4.5) matches the verified repin contract (ask refused while busy, :3892-3903;
worker joined before the arena and mapping go, :1560). Generated file: serve/qfn_engine.py untouched and the
generator rule moot - engines/qfn/serve/ and tools/saguaro/extract_qfn_engine.py do not exist in this tree
(REPORT:9-11's disclosure verified), serve/qfn_engine.py is the tree's engine file and it is not in the diff.
Tests: the plan names none and the task is design-only, so none run and none owed; §7's lists are the
implementation's and the manager's. Paths/secrets: committed content is the report alone; no secrets, no
out-of-repo path read or written (the recovery used git history; the gh api diff is public upstream content).
Commit hygiene: one commit, one file, no attribution trailers (full %B inspected).

**Findings, by severity - all record items in the report text; none touches the design or the verdict.**

- NIT-1 (REPORT:516-517, and the commit message): the claim "committed named-path force-added past the shared
  info/exclude that names it - line 1269" is not corroborated - `git check-ignore -v
  REPORT-plan-adaptive-residency.md` exits 1 (NO rule matches), while the adjacent PLAN rule does match at
  info/exclude:1268 and the sweep report's at :1231. Either line 1269 does not name the report or it names it
  in a form that does not match the path. Harmless - the file is committed and tracked, content unaffected -
  and the same NIT the kv-prefix-share review flagged for its own report (dd6a15561e).
- NIT-2 (REPORT:258-259, G3): the quiet-guard cites drift - p125y's guard is at generate.cpp:23745-23746
  (cited :23740-23741) and bl31 stage 4's at :23544-23545 (cited :23543-23544). The quoted guard text
  (`!conc_serving && !in_prompt_read && !share_live && cy_held_n == 0 && !adm_active && !pipe_inflight()`)
  is exact at both sites; only the line numbers are off (1-5).
- NIT-3 (REPORT:370-371, §3.4): "`blob_stable` / `prefetch` (`:5136`, `:2159`)" follows a generate.cpp cite
  (:14817) and reads as generate.cpp, but those line numbers are expert_source.cpp's (prefetch :5136,
  blob_stable :2159 - both verified there); generate.cpp:5136/:2159 are unrelated (a drive-speed comment /
  the vision rope table). The claim itself is true where the lines actually live.
- NIT-4 (REPORT:191-192, REPORT:329-330): two more drifts - the cudaHostAlloc-arena refusal is at
  expert_source.cpp:3571 and the WIN32 no-op at :3572-3573 (cited :3573-3574 / :3576-3578); the take-back's
  per-expert lock is `strata::platform::lock_resident` at ~:3859-3864 inside the restore loop (the cited
  :3826-3833 is the trims-erase + coldest-first walk). Both described patterns exist as claimed.
- NIT-5 (REPORT:45): "19 files" - scratch/pr2544.diff carries 20 distinct files (20 `diff --git` headers);
  the "~+350/-32" is right (351/32 content lines excluding the +++/--- headers).
- NIT-6 (REPORT:303-305): the house-pattern example list is partly off - `SAGUARO_Q8_ONE_COPY` is NOT
  default-off for its headline model (docs/SETTINGS.md:2500's default column: "Qwen4-35B-A3B only on CUDA
  (with `SAGUARO_Q8_SM60` on)", corroborated at :2506 "the Qwen4 default on Pascal"); `SAGUARO_GRID_PAD`
  (CHANGELOG.md:37, opt-in) and `SAGUARO_SFX_SKIP` (generate.cpp:7186, "default off") check out. The
  recommendation (ship `SAGUARO_RAM_BOUNDARY_RETREAT` default-OFF first) is unaffected - if anything the
  accurate examples make it stronger.
- INFO-1 (REPORT:42-45, :102-105): the PR metadata (author quanrennsxsb, head 198954ce2e, base 055e5ea9bc,
  the timestamps, OPEN/unmerged) and the maintainer's bench figures (17,139 -> 17,051; 441 -> 413; 352 -> 358)
  come from the gh api read and are NOT contained in scratch/pr2544.diff, so this review cannot corroborate
  them from the worktree - the metadata was not saved to scratch. Nothing contradicts them, and the report
  itself discloses that upstream never supplied the raw output (the -6.3 % conv row left unexplained), which
  is the honest reading.
- INFO-2 (REPORT:137-138): `Memory/cache_allocation.py` does not exist anywhere in this tree (`git log --all`
  for the path is empty); the 21.4-70.4 % figures are quoted from the comment at expert_cache.hpp:196-198,
  which cites that script. Faithful to the header, but the in-repo header line is the citable source.

**GPU / tests.** None run by this review, none owed for the change itself (no code, nothing built, no engine
run, no nvidia-smi - and the report ran none either, correctly: the plan names no test module). The §7 card
list stands as the manager's, unchanged: the CPU module list for an implementation (§7.1), the T4 x4 100K+
read under a RAM hog with the stall_gate shape (§7.2), the P40 31 GB community shape or the lowered-floor 2x
box (§7.3), mortar's game stand-in + 126K read + batch-16 + greedy-identity arms (§7.4), the Windows/HIP/CUDA
builds (§7.5) and Metal's nothing-owed (§7.6). The design's own default-off posture and the two
hard-won guards it inherits (the answered-check, the host-size-aware floor) are the right shape for the
manager's pressure-injection bars.

REVIEW-RESULT.md the only file written and committed; no code edited; no sub-agents; no questions asked;
relative paths only; no cd; no git stash; no git add -A; scratch/ untouched (the two recovery files verified,
not modified); no GPU of any kind touched; no tests run (the plan names none); no attribution trailers.