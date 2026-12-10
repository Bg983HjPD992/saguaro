# REPORT-notice-136-check

The plan (`PLAN-notice-136-check.md`) carried out on this worktree: enumerate every `port-*` / `dm1` / `lp1` /
`burst` entry of the 1.3.6 batch, read each branch's commits for "port" / license mentions, verify `NOTICE.md`
names each source + license, commit the missing `NOTICE.md` credits, and write this report. Docs only — no code,
no engine, `serve/qfn_engine.py` untouched; no GPU, no build, no `nvidia-smi`; nothing outside the worktree read
or written; relative paths only; no `cd` / `git stash` / `pkill -f` / `pgrep -f`; no sub-agents.

## Base and method

- **Base.** Fast-forwarded onto `release/1.3.5` (`4e48ba287 Saguaro 1.3.5`) per the plan's "Base:
  saguaro/release/1.3.5". The only `NOTICE.md` change on that base is the 1.3.5 Unsloth MTP-graft paragraph
  (`d713cf6ee`), which this task leaves untouched. *Disclosure:* the plan's base line names the release branch;
  the sibling 1.3.6 tasks (`saguaro/q1-c135-changelog-check`, `saguaro/q1-c136-changelog-draft`) sit on
  `d4762a34c Saguaro 1.3.5-rc5`, and the c136 review records fast-forward-onto-release-history as the house
  convention, so the fast-forward is the consistent reading.
- **Method — and why the plan's command is not the one used.** The plan says to read each branch with
  `git log release/1.3.5..saguaro/q1-<task>`. That range is misleading for the `NOTICE.md` question: nearly every
  unmerged branch sits on a base *older* than 1.3.5, so `release/1.3.5..$b` (and `git diff release/1.3.5 $b --
  NOTICE.md`) shows the 1.3.5 Unsloth paragraph as "removed" on almost every branch — a base artifact, not a
  credit. The reliable test is each branch's `NOTICE.md` diff against **its own merge-base with `release/1.3.5`**:
  a branch genuinely adds a credit only if that diff carries added credit lines beyond the Unsloth paragraph.
  That test was run over all 44 unmerged branches (`scratch/notice-136/merge-status.txt`,
  `scratch/notice-136/branches.txt`).
- **`CARD-BATCHES.md` is unavailable.** The plan says to copy
  `/data/llm/logs/opencode-dev/plans/q1/CARD-BATCHES.md` in, but that path is outside the worktree (forbidden by
  the run brief) and the file has no copy in the worktree, in `ref/`, or in any git history. Substitute used, as
  the prior 1.3.6 CHANGELOG task did: `INT-136-LIST.md` on `saguaro/q1-int-136`, which carries the same batch
  inventory. *Disclosure:* the substitute is a different file from the one the plan names; the branch enumeration
  below was taken from `git branch` directly, so it does not depend on the substitute.

## Branch inventory

46 local branches match `saguaro/q1-(port|dm1|lp1|burst)`. **2 MERGED** (ancestors of `release/1.3.5`):
`burst-a`, `burst-replay`. **44 UNMERGED** (the pending 1.3.6 work). Verdict per branch:

| Verdict | Branches |
|---|---|
| **Credit added by this task's consolidation** (7) | `port-poly-draft-head`, `port-poly-basinkv`, `port-basalt-draft-costing`, `port-basalt-gate-expf`, `port-basalt-memhold`, `port-mmap-page-bound`, `port-ple-reader-lock` |
| **Credit added by this task** (1) | `port-basalt-robustness` |
| **No credit owed — DankAttn idea-only** (3) | `burst-b1`, `burst-b2`, `burst-b-attn` |
| **No credit owed — original code, opt-in weights in README** (1) | `dm1-qwen4-dmtp` |
| **No credit owed — report/review-only, no code** (8) | `port-basalt-drafter-graphs`, `port-basalt-glm-kv-int8` (ALREADY-HAVE), `port-basalt-sizing`, `port-ling-topk`, `port-qwen4-toolcall-serve`, `port-poly-stage-next`, `port-poly-batchmtp-prefix`, `port-poly-defect-audit` |
| **No credit owed — Strata/Maya upstream port, covered by the existing tree-wide credit** (20) | `lp1-loop-adapter`, `port-maya-630`, `port-maya-941-metal`, `port-maya-960`, `port-maya-1045`, `port-maya-1166`, `port-glm-hc3-deadlock`, `port-gu-nt512`, `port-hip-kv-graphs`, `port-hy4-lend`, `port-ds4-layer-yield`, `port-strata-c1-drafting`, `port-strata-dflash2-hip`, `port-strata-mixed-pack-t4`, `port-strata-mtp-vram`, `port-poly-hip-gdn-mma`, `port-poly-hip-gdn-scan`, `port-poly-indexer-tiled`, `port-poly-looped-sidecar`, `port-poly-qwen4-fusion` |
| **No credit owed — internal port / build fix, not an external source** (4) | `port-card-batch`, `port-ds4-decode-graphs`, `port-hip-int8-prefill`, `port-idx-fp16-rope-lazy` |

The merge-base `NOTICE.md` test confirms exactly the 7 branches in the first row add a credit; the robustness
branch (second row) is the one genuine external port that did **not** carry its own credit (below).

## Findings — credits added

Two external sources are ported by the batch and were not named in `NOTICE.md` on the 1.3.5 base. Both are now
named, with license and copyright, in two commits:

**`f7377e596` — PolyStrata and Basalt (with NInfer folded in).**

- **PolyStrata** (`engines/qfn`, MIT License, Copyright (c) the PolyStrata contributors,
  <https://github.com/simplexai-labs/PolyStrata>): the 2-bit MTP draft head's kernels and draft vocabulary
  (`src/kernels/cuda/mtp_head2.cu`, `include/strata/kernels/mtp_head2.hpp`, `data/draft_vocab_qwen4.bin`, from
  their `engine/src/poly/qwen4.cu`'s `q4_head2_*` kernels and `terminal/data/draft_vocab.bin`,
  `SAGUARO_MTP_HEAD2`) and the opt-in BasinKV sparse-KV offload (`src/basinkv/`). The BasinKV port is a
  clean-room implementation informed by BasinKV (Zellige AI, <https://github.com/zellige-ai/basinkv>, Apache-2.0)
  and the OasisKV lookahead-prefetch architecture (Xiao, Cho, et al., arXiv:2608.08097, 2026). Contributing
  branches: `port-poly-draft-head` (`5f5b8e809`), `port-poly-basinkv` (`a39c35dd3`).
- **Basalt** (`jesdga95/basalt`, MIT License, Copyright (c) 2026 Jesús Gulfo,
  <https://github.com/jesdga95/basalt>) ported in `engines/qfn`: the draft policy's calibrated draft-acceptance
  bins and cost-aware draft rule (the `DraftRule` controller's survival blend is itself a port of NInfer's
  speculative controller, <https://github.com/Neroued/ninfer>, Neroued and contributors, Apache-2.0); the fused
  hyper-connection read's decode write-gate exp consistency; the page-locked holds' locked-memory hardening; the
  SSD expert page cache's file-page budget; and the PLE reader's worker/collect concurrency. Contributing
  branches: `port-basalt-draft-costing` (`1ef7ed90c`), `port-basalt-gate-expf` (`84bb34822`),
  `port-basalt-memhold` (`247aee4c8`), `port-mmap-page-bound` (`91010ffd7`), `port-ple-reader-lock` (`fb855b3ae`).

**`f00d8fc5f` — the Basalt credit also names the expert-pool dispatch robustness series.** `port-basalt-robustness`
is a genuine Basalt code port — its commit `1a489ab42` says "Port of the basalt robustness series (item 7 audit)",
referencing Basalt commits `1cb7efe5` (the `expert_pool_dispatch_multi` job-map reset on every dispatch exit) and
`1c429127` (the device-planned branch's residency-table guard), changing `engines/qfn/src/core/expert_source.cpp`
(+20/−8) — but the branch carries no `NOTICE.md` credit and its report never discusses the credit, so the
consolidated Basalt paragraph's enumeration did not cover it. Added to the list so the credit is complete.

## Findings — no credit owed (verified)

- **DankAttn is idea-only.** The `burst-a` merge (`86a7b6cc0`) states "no DankAttn code is ported, so NOTICE.md
  carries no credit, per the plan's 'if code is ported'". The only in-tree "DankAttn" hits are comments describing
  the arm's bet shape (`engines/qfn/include/strata/spec/draft_policy.hpp:100`,
  `engines/qfn/include/strata/spec/suffix_drafter.hpp:44`, `engines/qfn/src/program/generate.cpp:14627`).
  `burst-b1` is the `SAGUARO_BURST_WIDE` verify-window work, `burst-b2` the AIMD bet idea, `burst-b-attn` a
  docs fix — none ports DankAttn code. `burst-replay` is a research report only.
- **Piggy12 / DMTP is an original implementation, not a port of Piggy12 code.** `saguaro/q1-dm1-qwen4-dmtp`'s
  only user-facing change is the README models-list row (`cec5c58ba`) naming `Piggy12/Qwen4-35B-A3B-dmtp`,
  Apache-2.0, "downloaded only when you choose it" (`README.md:127-129`); the DMTP drafter code (`da5e51b2a`) is
  already merged pre-1.3.5 and is original. The opt-in weights are named in the README, so no `NOTICE.md` credit
  is owed.
- **The report/review-only Basalt branches carry no code.** `port-basalt-drafter-graphs`, `port-basalt-glm-kv-int8`
  (its commit is literally "ALREADY-HAVE") and `port-basalt-sizing` change only `REPORT-*.md` / `REVIEW-RESULT.md`
  (0 non-report files each); `port-ling-topk`, `port-qwen4-toolcall-serve`, `port-poly-stage-next`,
  `port-poly-batchmtp-prefix`, `port-poly-defect-audit` likewise have no non-report commits.
- **The Strata/Maya ports are covered by the existing tree-wide credit.** `NOTICE.md:3-8` already credits Project
  Maya and Strata (MIT, notices kept in `LICENSE` / `engines/qfn/LICENSE`), and `NOTICE.md:12-15` credits the
  Strata packs. `lp1-loop-adapter` is a Strata/Maya upstream port (its commits reference upstream `c620e729c`,
  `0703867d1`, etc.) and made no `NOTICE.md` change; the `port-maya-*`, `port-strata-*`, `port-glm-*`,
  `port-gu-*`, `port-hip-kv-graphs`, `port-hy4-lend`, `port-ds4-layer-yield` and `port-poly-hip-gdn-*` /
  `port-poly-indexer-tiled` / `port-poly-looped-sidecar` / `port-poly-qwen4-fusion` branches fall under that
  credit (the branch reviews confirm it, e.g. `port-glm-hc3-deadlock`: "NOTICE.md:3-7 already credits Project
  Maya/Strata"). `port-poly-hip-gdn-mma` ports Strata's `gdn_wmma12.inc`, already credited.
- **The internal ports / build fixes are not external sources.** `port-card-batch` (an `update_results` fix),
  `port-ds4-decode-graphs` (a `glm_fast.cu` `<cstring>` build fix), `port-hip-int8-prefill` (the trunk's
  register-direct int8 WMMA GEMM on HIP) and `port-idx-fp16-rope-lazy` (a `qsa_rope_move` FP16 refusal state read)
  port no external source that needs a `NOTICE.md` credit.

## Disclosures and caveats

1. **`CARD-BATCHES.md` was not available** (outside the worktree, no in-repo copy); `INT-136-LIST.md` on
   `saguaro/q1-int-136` was used as the substitute, and the branch enumeration was taken from `git branch`
   directly so it does not depend on the substitute.
2. **The base was fast-forwarded** onto `release/1.3.5` (`4e48ba287`); the plan's base line names the release
   branch and the sibling 1.3.6 tasks' convention supports it.
3. **The plan's `git log release/1.3.5..$b` range is misleading for the `NOTICE.md` question** (base artifact);
   the merge-base comparison was used instead, as described above.
4. **Duplication / merge-conflict caveat.** The seven credit-carrying port branches each carry their own
   `NOTICE.md` credit on their own base. This task consolidates those credits into the tree-wide `NOTICE.md` on
   the release base so the credit is present regardless of merge order. When those branches merge into 1.3.6,
   their own `NOTICE.md` paragraphs will sit alongside (or conflict with) these two — the manager should expect a
   `NOTICE.md` merge conflict at 1.3.6 integration and resolve it by keeping one consolidated PolyStrata + Basalt
   credit. The robustness credit (`f00d8fc5f`) has no such conflict, since `port-basalt-robustness` carries no
   credit of its own.
5. **No test module reads `NOTICE.md`** (it is markdown; the docs-gap CI tests cover `SETTINGS` / `MODELS` /
   `USING` only), so no test was run — the plan names none for a docs-only change.

## Commits

- `f7377e596` — `NOTICE.md`: credit the 1.3.6 port batch's two external sources — PolyStrata and Basalt (with
  NInfer folded in).
- `f00d8fc5f` — `NOTICE.md`: the Basalt credit also names the expert-pool dispatch robustness series.

Both are named-path commits of `NOTICE.md` only; no attribution lines. This `REPORT` is force-added past the
shared `info/exclude` that names `REPORT-*.md`, the house way for the task's report; the `PLAN` is left
uncommitted.