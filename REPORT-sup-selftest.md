# sup-selftest report

## What I did

Carrying out `PLAN-sup-selftest.md` (role: coder) in this worktree, I resumed after an
interrupt: `git status`/`git log --oneline -10` showed a clean tree whose newest commit was
still the 1.2.4 merge (`ab28e4d4a`), i.e. neither numbered step had landed, so I did step 1
and step 2 from the top without redoing anything already committed. For step 1 I read the
first 20 lines of `README.md` and wrote a two-line summary of the project - an independent
fork uniting Project Maya's engines that runs very large MoE models (GLM-5.3-Flash,
DeepSeek-V4.1-Flash-1017, MiniMax-M3.1-Flash, Qwen3.8-Flash-Next, Hy4-Flash, Inkling 2 Mini)
on the user's own GPUs, each model behind its own expert-paging engine (GPU / RAM / NVMe)
that auto-tunes to measured hardware, all behind one server, one web UI and one OpenAI- and
Anthropic-compatible API - into `./NOTES-selftest.txt`, and committed it. `./ref/` was present
(`glm.py`, `load.py`, `upstream-llama.cpp`) but the plan's two steps needed nothing from it,
so I left it untouched. For step 2 I wrote this report and committed it. Per the plan and the
operator's constraints I ran no tests, builds, servers or GPU work, edited no sources
(`serve/qfn_engine.py` in particular was not touched), used only relative paths, and staged
only the files each step changed (never `git add -A`).

## What changed / files

- `NOTES-selftest.txt` (new, 2 lines) - step 1, commit `4b8c06e68`.
- `REPORT-sup-selftest.md` (new, this file) - step 2, committed next. It matches the checkout's
  local `info/exclude` rule `REPORT-*.md` (line 28 of the shared git dir's exclude file, not
  `.gitignore`), so it was staged with `git add -f`, the same way `c96d231c2` records force
  adding `REVIEW-RESULT.md` "as the sibling reports".

## Tests run and their results

None: `PLAN-sup-selftest.md` line 5 says "Do not run tests, builds, servers or GPUs."
Verification was limited to `git status`, `git log`, and `git show --stat` on the new commits.

## Open questions

1. Should `NOTES-selftest.txt` live in the repo long term, or is it a disposable self-test
   artifact to be dropped once the supervisor's checks are done?
2. The plan names no test modules, yet the operator's constraints describe running "ONLY the
   test modules the plan names" - if a follow-up selftest plan does name some, which module(s)
   are intended for the supervisor path?
3. `info/exclude` ignores `REPORT-*.md` repo-wide (shared by every worktree of this clone); if
   that rule means review/self-test reports are meant to stay uncommitted, should this step-2
   commit be dropped (or the report moved under a non-ignored path) before the branch merges?
4. `./ref/` is present with `glm.py`, `load.py` and `upstream-llama.cpp`; nothing in this plan
   referenced them, so it is unclear whether another plan (or a later step) is meant to use
   them as a reference tree.
