# docs/spec - the spec, the architecture, the decision record and the migration plan

These files are the source of truth for Saguaro's design, in the repository so the spec trace
(`tools/spec/trace.py --check`) runs green on every branch. They were moved here verbatim from the
agent-only `ref/` folder (which is git-excluded and never merges); `ref/` no longer feeds the tools.

| file | what it is |
|---|---|
| SPEC.md | the system specification (rule tables: CTX, MEM, LIFE, ... VER) |
| ARCH.md | the architecture (layers, components, gates) |
| DECISIONS.md | the single decision log, D-001.. (VER-5) |
| DECISIONS-p3.md | Ken's answers to the P3 breakdown's open questions |
| MIGRATION.md | the migration plan (phases P0..P11) |

## Signing

DECISIONS entries are signed by Ken only (VER-5: the manager records, Ken alone signs; agents and the
designer may propose, never sign). A change to a DECISIONS entry is not a decision until Ken signs
the changed entry - `tools/test_decisions_signed.py` fails when a changed or new entry carries no
signature.

## How a change is made

A PR touching `docs/spec/` - proposed by anyone, merged only with Ken's signature on the change:
the PR's diff to DECISIONS.md must show the changed (or new) entry signed by Ken, and `tools/spec/trace.py --check`
plus the signing test must pass on the branch. Chat, code comments and review notes never count as
decisions; only an entry in DECISIONS.md does.