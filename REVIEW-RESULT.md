# REVIEW-RESULT-p40-batch-anomalies

**Verdict: MERGE** (report-only run; no code in the diff).

Reviewed `git diff aaf9e5805a..HEAD` (one commit, `07f5270179`, `REPORT-p40-batch-anomalies.md` +307/-0) against
`PLAN-p40-batch-anomalies.md` and the report itself, read-only. No GPU touched; the two named CPU test modules were
re-run by me and pass (see §3). REVIEW-RESULT.md is the only file written and committed (named path).

## 1. Scope and diff hygiene

- The diff is exactly one file: `REPORT-p40-batch-anomalies.md`. No code, no generated file
  (`serve/qfn_engine.py` untouched — nothing to regenerate), no build files. The report's "Changes: none" claim
  matches the diff. Working tree clean after review.
- Commit hygiene: single named-path commit, no Co-Authored-By / Claude-Session / Assisted-by trailers (grep count 0
  over the commit message). The report's claim that it was "force-added past the shared info/exclude" is not
  verifiable from inside the worktree (`.git/info/exclude` shows no matching rule) — moot, the file is tracked.
- No paths outside the repo in the deliverable: every cited path is in-repo (`engines/qfn/...`, `serve/...`,
  `tools/qfn_fit.py`, `ref/issue-4-comment-1215.md`, `scratch/ref-ggml/...`). `scratch/` is gitignored
  (`.gitignore:22`, confirmed with `git check-ignore -v`) and stays out; the referenced scratch artifacts
  (`scratch/ref-ggml/mmq.cuh`, `REPORT-i4-mmq-direct-verify.md`, `REPORT-rp1-repeatability-p40.md`) are present
  locally. No secrets, no tokens, no host paths beyond the venv python the run was allowed.
- Feature-OFF behaviour: unchanged by construction — the diff contains no runtime code.
- Locks/threads/stdout: no new code; the report's log-interleaving observations (BDONE on stdout flushed at
  `generate.cpp:18222`, bdone_say on stderr at `:16520-16527`) match the tree.

## 2. Report claims re-verified at file:line (spot-check, all confirmed)

Anomaly 1:
- `generate.cpp:18268` budget end `slot_end(b, ram ? "ram" : vram ? "vram" : "length", true)` — exact; the
  surrounding stderr line (`:18264-18267`, "the slot budget has no room to grow (SAGUARO_ELASTIC_SLOTS_MIB)"),
  the P124e round-6 comment (`:18262-18263`), the documented-deliberate comment (`:18193-18194`), `slot_grow_or_end`
  (`:18236`), the give-floor (`:17526`), the growth check `need = sl.p + cells_ahead(...)` (`:19392-19398`),
  "nothing elastic about this slot" (`:17495`), elastic mode (`:288-300`), VMM gate
  `qsa_set_vram_elastic_main(vram_main && vmm_available(primary_device))` (`:6680-6681`), `vmm_available`'s
  `CU_DEVICE_ATTRIBUTE_VIRTUAL_MEMORY_MANAGEMENT_SUPPORTED` check (`engines/qfn/src/core/vmm.cpp:101-105`),
  `vmm_reason`'s doc line (`engines/qfn/include/strata/core/vmm.hpp:34-38`) — all exact.
- Verification-exact citations: `generate.cpp:18948`, `:7242`, `:16214`, `:16220`, `:28385`, `:30687` — all present
  and say what the report claims.
- `prefill.cpp`: `mmq_plan()` static taken once (`:1431`), direct gating block (`:1474-1494`) with the overread
  guard at `:1486`, prompt-path direct at `:5819`/`:5864-5873` — confirmed. `mmq_kq_loader.cpp:1-4` and `:70-72`
  (tab lib opened "before the expert cache is sized", `=2` opens it too) — exact. `iq_kernels.cu:796` (Qwen4
  H 2048 / FF 512) — exact. The `sm61-grp-kl-gap` branch exists and is unmerged into this HEAD
  (`git branch --merged HEAD` does not list it) — confirmed.

Anomaly 2:
- The slot-end call-site table matches `grep -n 'slot_end('`: `:18268` (budget), `:18514`/`:19190` (vram),
  `:18763`/`:18901` (nonfinite), `:18825`/`:18918` (fast-lane / window stop-length-cancel with the fin chains at
  `:18822-18823` / `:18914-18916`) — all exact.
- `window_plan.hpp:168-175` `accepted()` with the `pick[k-1]==tok[k] && !eos[k-1] && produced+k+1<=max_new &&
  p+k+2<=max_context` cap at `:172` — exact; an EOS draft cannot commit unless the target picked it.
- Emitted token is the target's `outb[i + j]` (`generate.cpp:18906`) — exact.
- Server side: `slot_held` kept on `length`, cleared on `vram`/`nonfinite` (`serve/qfn_engine.py:2680-2683`),
  `raise_bad_finish` (`:384-391`), BYIELD booking (`:2489-2491`); cut/resume `cur, left = list(ids) + produced,
  max_new - len(produced)` (`serve/server.py:7838`), step-aside (`:7674-7688`), retry-once pre-first-token
  non-finite only (`:8126-8152`, `NONFINITE` at `:987`), room clip `min(max_new-n, room)` with `CTX_SLACK = 8`
  (`:8165-8166`, `:294`), mid-answer non-finite → `finish="error"` + `EngineFault` (#827, `:8496-8515`) — all exact.
- `tools/qfn_fit.py:142` `GENERIC_ENV` with `SAGUARO_ELASTIC_SLOTS=1`, `SAGUARO_ELASTIC_SLOTS_GIVE=1` — exact.
- `serve/test_batch_admit_fallback.py:8` ("The 1.3.4 bug's shape ... finish length") — exact.
- Reporter citation `ref/issue-4-comment-1215.md`: the 974/1420-vs-1500 paragraph and the drafter guess (`:26-34`,
  guess at `:34`), the 8-at-once rep with the 91/72-token early stops (`:38`), the `p40_sweep.sh` patch (`:53-104`)
  — all present. The patch's `match_summary` does key on the latest `admitted` line before the `answer done` line
  and falls through to `SUMMARY` first, as §3 claims; both log formats exist in the tree
  (`generate.cpp:16483` admitted, `:16523` answer done).
- `bdone_say` written only when `produced > 0`, stderr (`generate.cpp:16520-16527`) — exact.

The verdicts themselves (anomaly 1: no order-dependent mechanism on sm_61, the `=1` effect is resource-side via the
pre-sizing library open; anomaly 2: the budget end is the only fitting mechanism, deliberately not fixed here) are
arguments over these citations, and the citations hold. The "not fixed" reasoning is sound: the `keep=true`/`length`
token is load-bearing for the server's cache reuse (`qfn_engine.py:2680` vs `:2681-2683`), so a unilateral token
change would break documented behaviour — deferring a protocol change to the manager is the right call for an
unattended study run.

## 3. Tests

- Re-run by me (CPU only, venv python), one at a time: `serve.test_qfn_vram_finish` — 6 tests OK;
  `serve.test_batch_admit_fallback` — 12 tests OK. Total 18 OK, matching the report's claim. These pin the
  server-side finish handling the diagnosis rests on; with no code changed there is nothing else to exercise.
- No new tests were written; with a zero-code diff that is consistent (the report explains why the decode-growth
  path has no CPU-testable surface without a protocol refactor).

## 4. GPU tests left to the manager (none run here; carried from the report §5)

1. Anomaly 2 repro with log capture (8 concurrent ~2K-prompt conversations, 256 tokens, greedy; per rep capture the
   `answer done (<fin>)` lines, any `elastic slot … ends` / `non-finite` lines, and the API `finish_reason` /
   `completion_tokens`).
2. The VMM question: the start-up ENGAGED / fell-back line (`vmm_reason()`) on the 2x P40 — settles whether the
   budget path was live at all.
3. Budget A/B (only if live): raise `SAGUARO_ELASTIC_SLOTS_MIB` or `SAGUARO_ELASTIC_SLOTS=0`, re-run — if the early
   stops vanish, the budget end is confirmed.
4. Anomaly 1 cache-fair A/B: `SAGUARO_MMQ_DIRECT` default vs `=1` vs `=2`, several fresh-server reps each;
   predictions in report §1 (default repeatable; `=1`/`=2` variable from the same text set).

## 5. Findings by severity

**Correctness:** none. **Bugs in the deliverable:** none.

NITs (no action required for merge):
- NIT-1 `REPORT-p40-batch-anomalies.md:107` says the slot_end call sites are listed "exhaustively", but the table
  omits `generate.cpp:18773` (`slot_end(b, "cancel", false)`, the fast-lane prompt-read cancel). It ends a prompt
  read, not an answer, so the anomaly-2 argument is unaffected — but "exhaustively" overstates by one site.
- NIT-2 `REPORT-p40-batch-anomalies.md:264` cites `fl_verdict` at `:18760`; the lambda is defined at
  `generate.cpp:18752` (`:18760` is inside it; the table's `:18763` nonfinite cite is exact).
- NIT-3 `REPORT-p40-batch-anomalies.md:7` claims the report was "force-added past the shared info/exclude"; no such
  rule is visible from the worktree. Unverifiable either way; the file is tracked, so moot.

## 6. Run constraints

UNATTENDED run honoured: no questions asked, no sub-agents, relative paths only, no `cd`, no `git stash`, no
`git add -A` (the single commit names `REVIEW-RESULT.md`), scratch not needed (no temp files written), no GPU, no
engine, no `nvidia-smi`, no paths outside the worktree. The two test modules named in the plan/report were run, one
at a time, CPU-only.