# REPORT - docs-pss-stall

Plan: `PLAN-docs-pss-stall.md` - add a troubleshooting entry for host tools that read PSS/smaps freezing engine launches (GitHub #33). Docs only.

## What changed

- `docs/TROUBLESHOOTING.md`: added one bullet after the "Slow, with the SSD busy all the time" entry, following
  the doc's symptom/cause/fix format:
  - Symptom: a prompt read or an answer pauses ~0.5-1 s about once a minute, one card idle.
  - Cause: a host tool reading PSS or `/proc/<pid>/smaps` of the engine's process (Proxmox's ksmtuned runs
    `ps -C kvm -o pss` every ~61 s; some monitoring agents do the same); walking a mapping that large blocks the
    engine's launching thread.
  - Fix: use RSS (`KSM_PS_METRIC=rss` in `/etc/ksmtuned.conf`), or stop the tool.
  - Credit: reported on GitHub #33 (linked).

No other files changed.

## Files touched

- `docs/TROUBLESHOOTING.md` (commit `ea9500f1c`)

## Tests run and results

- `python3 tools/test_repo_tidy.py` - 1 test, OK.
- HIP syntax check (CPU-side compile check, no GPU use):
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax
  --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` - "compiles clean for gfx1201"
  (app 2/2, engines/qfn 264/264, ggml 56/56, models 35/35, runtime 14/14, scratch 6/6, src 192/192, tests 75/75,
  tools 2/2). Output kept in `scratch/hip_syntax_check.out`; build tree under `scratch/hip-syntax/`.

## GPU tests left to the manager

None - the plan is docs-only and the HIP syntax check is CPU-only; no CUDA/HIP binaries were run, no engine started.

## Open questions

None.