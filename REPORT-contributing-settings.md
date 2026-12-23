# REPORT - contributing-settings (GitHub #33)

Docs-only plan step, carried out in full.

## What changed

- `CONTRIBUTING.md` (lines 24-28): the "New settings" bullet rewrote from "New settings are `SAGUARO_*`
  environment variables ... with a row in docs/SETTINGS.md" to: a new setting is a key in
  `config/settings.toml` - never a `SAGUARO_*` env variable (a new env read fails
  `tools/check_env_ban.py`; every seeded entry says `env = false`); an entry carries a type, a default,
  `choices` for a string, `env = false`, a rule and a doc; `sm61_dense_mmq` named as the model entry and
  `docs/SETTINGS-1.4.md` pointed at as the guide; off or at today's behaviour by default unless measured
  better.
- The rest of CONTRIBUTING.md carries no other env-variable advice (grep for `env`/`SAGUARO_` matched only
  that bullet), so nothing else needed fixing.

## Files changed

- `CONTRIBUTING.md` (commit `6e3f823e7`, one file, +5/-2)

## Tests run and results

Both named by the plan, CPU-only, run one at a time:

- `python3 tools/test_repo_tidy.py` - Ran 1 test, OK.
- `python3 tools/check_env_ban.py` - "env ban: 3139 reads, all in the allowlist (2282 pairs)", exit 0.

No GPU work was needed or done (docs-only change); no HIP syntax check applies (no HIP source touched).

## Open questions

None. The old bullet's pointer to `docs/SETTINGS.md` was dropped per the plan in favour of
`docs/SETTINGS-1.4.md`; note that `docs/SETTINGS.md` remains the generated complete reference (regenerated
by `tools/gen_settings_doc.py` from `settings.toml`), so a new key gets its row there automatically -
mentioned in neither doc as contributor action, which matches the plan's wording.