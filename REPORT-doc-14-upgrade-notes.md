# REPORT-doc-14-upgrade-notes - the "upgrading from 1.3 to 1.4" page

Branch `saguaro/q1-doc-14-upgrade-notes`, base `int-14b` (`8136ddd990`). One file written and committed:
`docs/UPGRADING-1.4.md` (61 lines, commit `bae485a046`). This report is force-added past the shared
`info/exclude` that names `REPORT-*.md`, the house way. Docs only: no code, no test, no GPU, no engine,
no `nvidia-smi`, no path outside the worktree.

## What changed

`docs/UPGRADING-1.4.md`, new. Sections: intro; Config changes (`settings.toml`, Removed `SAGUARO_*`
switches, Config validity check); Memory accounting on the Monitor; Priority ranks; Turbo per chat;
Removed pieces; Windows builds; Update path. Every feature that is not built yet is marked "planned"
with the phase that builds it (plan line 10). Plain short sentences, no marketing, no em dashes
(verified: 0 em dashes, 0 non-ASCII characters).

## Tests run

None. The plan names no test module and the job is documentation only. What was verified instead:

- `docs/UPGRADING-1.4.md`: 0 em dashes, 0 non-ASCII characters, 61 lines (plan line 10).
- The seven `settings.toml` keys the page names are present in `config/settings.toml`:
  `force_config` (:25), `memory_mode` (:32), `ram_cap_mib` (:40), `vram_cap_mib` (:48),
  `full_context_conversations` (:57), `ignore_machine_profile` (:66), `turbo` (:73).
- The `--update` behaviour the page describes matches `docs/SETUP.md:389` (fetch + check out a ref,
  rebuild the engines of every installed config whose source changed, never starts a server).
- The page's only link, `../README.md`, resolves.

## Every claim and where it comes from

Sources: `ref/PLAN-migration.md` (phases P0-P7, cited by item number), `ref/DECISIONS.md` (D-001..D-040),
the CHANGELOG `1.4.0-beta.1` section (read from commit `23db32e5d8`; see O6), `docs/SETUP.md`, and
`PLAN-doc-14-upgrade-notes.md` (cited by line).

### Intro (page lines 3-7)

| Claim | Source |
|---|---|
| "1.4 is the rework of the engine and the server." | Paraphrase. CHANGELOG 1.4.0-beta.1: "the foundation of the 1.4 rework"; the scope is `ref/PLAN-migration.md` P4 (main() split), P5 (wire), P7 (engines onto the runtime), P11 (server split). Not a quote - see O7. |
| "The first prerelease, 1.4.0-beta.1, is the foundation of that rework." | CHANGELOG 1.4.0-beta.1, first sentence. |
| "It does not change how a model answers." | CHANGELOG 1.4.0-beta.1: "with no intended change in how a model answers" - see O7. |
| "It is a test release for the gates on every host, not a release candidate." | CHANGELOG 1.4.0-beta.1, verbatim. |
| "A feature that is not built yet is marked 'planned' with the phase that builds it." | Plan line 10. |

### Config changes - settings.toml (page lines 13-16)

| Claim | Source |
|---|---|
| "1.4 adds `config/settings.toml`, a typed, validated user-settings file." | D-005 ("typed validated user settings"); P2 item 6 (P2a). |
| "A new setting goes to this file, never to a `SAGUARO_*` environment variable." | P2 item 6 ("the env ban for new keys"); `config/settings.toml:13` ("a setting goes to this file, never to env"); D-040 (`tools/test_engine_env_names.py` no bare reads). |
| The first keys are `force_config`, `memory_mode`, `ram_cap_mib`, `vram_cap_mib`, `full_context_conversations`, `turbo`, `ignore_machine_profile`. | P2 item 6 (P2a), the key list verbatim; all seven verified in `config/settings.toml`. |
| "The file and its validator are built (P2a)." | P2 item 6; the file is in the tree at `int-14b` (merge `a7b0c23511`). |
| "P6 completes the file." | P6 item 1 ("config/settings.toml complete"). |

### Config changes - Removed SAGUARO_* switches (page lines 20-22)

| Claim | Source |
|---|---|
| "`SAGUARO_ELASTIC_SLOTS_MIB` is removed (P3)." | P3 item 13. |
| "Every `SAGUARO_*_SLOT_DIR` is removed (P7)." | P7, "Deleted at the end". |
| "`SAGUARO_GLM_BESIDE_STREAM` is removed with the GLM port (P7)." | P7, GLM port row (ARCH 19). |
| "Setup keeps refusing `--backend intel`." | D-016. |

### Config changes - Config validity check (page lines 26-30)

| Claim | Source |
|---|---|
| "planned (P3)." | P3 item 1. |
| "The load checks a config's guarantee against the box's VRAM and RAM." | D-001 ("the guarantee must physically exist in VRAM + RAM at setup/load (not pinned); disk does not count"); D-019 (the host-capacity formula). |
| "A config whose guarantee cannot physically exist is rejected with numbers and a valid suggestion." | D-001 ("an impossible config is rejected with numbers + a valid suggestion"); P3 item 1 ("config validity at load (stop on invalid)"). |
| "The setup offers the suggestion." | P3 item 1 ("and in setup (offer the suggestion)"). |
| "`force_config`, set in the config file only, accepts an invalid config and runs it shared, labelled FORCED." | D-019 ("NEW force_config (config file only) ... load line + /metrics say FORCED"); D-020 ("force_config is the only way past (continues shared, labelled FORCED)"); P3 item 9. |
| "During `--update`, an invalid config is not silently switched to." | D-033 ("Never silently shrink, never silently force, never leave the service down"). |
| "A terminal offers the suggested valid context, `force_config`, or cancel." | D-033 (the three offers); P3 item 12 (CTX-8 update check). |
| "An unattended update stops before switching and the old release keeps running." | D-033; P3 item 12. |

### Memory accounting on the Monitor (page line 34)

| Claim | Source |
|---|---|
| "planned (P3). The Monitor shows the new memory accounting: a red context segment and an over-allocation notice." | Plan line 7 only - no plan item or decision names it. Phase inferred, see O3. |

### Priority ranks (page lines 38-40)

| Claim | Source |
|---|---|
| "planned (P5)." | P5 item 4. |
| "Requests get priority ranks 0-9, replacing high/normal/low." | D-004. |
| "A higher rank gets precedence and a larger share." | D-004. |
| "Rank 0 is idle time only." | D-004. |
| "A client may request a lower rank than its principal's, never higher." | D-018; D-035. |
| "Behind llama-swap the default rank is 5, so a request there may only lower its rank." | D-035 ("default 5 behind llama-swap"); D-018 (default rank 5). |

### Turbo per chat (page lines 44-46)

| Claim | Source |
|---|---|
| "planned (P6)." | P6 item 8. |
| "Turbo is the lossy fast mode." | D-034 ("fast mode and Turbo are one concept named Turbo"); D-010 (the lossy-fast-mode seam); D-023. |
| "The per-chat Turbo button is the explicit opt-in. Chats start off." | D-034. |
| "The model config makes Turbo available and sets its level." | D-034. |
| "When Turbo is unavailable there is no button and a request cannot enable it." | D-034. |
| "Turbo and exact caches never cross." | D-034 ("saved context tagged by mode, Turbo and exact caches never cross"). |

### Removed pieces (page lines 50-51)

| Claim | Source |
|---|---|
| "The SYCL (Intel) target is removed." | D-016; P1 item 2; CHANGELOG 1.4.0-beta.1. |
| "Intel comes back as a planned runtime backend." | CHANGELOG 1.4.0-beta.1 (verbatim); D-016 ("design the backend interface so SYCL plugs in later for every family"). |
| "Setup keeps refusing `--backend intel`." | D-016. |

### Windows builds (page line 55)

| Claim | Source |
|---|---|
| "1.4 builds every family on Windows, with CUDA and HIP, in CI." | D-015; P1 item 5. |
| "CI builds exactly what ships." | D-021; P1 item 5. |

### Update path (page lines 59-61)

| Claim | Source |
|---|---|
| "Update with `./saguaro.sh --update`." | `docs/SETUP.md:324`, `:389`. |
| "It fetches and checks out a ref, then rebuilds the engines of every installed config whose source changed." | `docs/SETUP.md:389`. |
| "It never starts a server." | `docs/SETUP.md:389` ("Never starts a server"). |
| "The stock `--update` verifies the build stamp and rebuilds from a clean build dir on mismatch." | D-029. |
| "The 1.3.x line keeps hotfixes on `release/1.3.x`." | Plan line 9 only - see O4. |

## Open questions

- **O1 - "renamed" switches are not named anywhere.** Plan line 6 asks for "renamed/removed `SAGUARO_*`
  switches". No rename of a `SAGUARO_*` switch appears in `ref/PLAN-migration.md` or `ref/DECISIONS.md`;
  the only "renamed" in the sources is Turbo per chat (D-034, risk R29), which the page covers in its own
  section. The page therefore lists removals only. If a rename exists, it needs a source before it is added.
- **O2 - the plan and the decisions disagree on the config validity check.** Plan line 6 says the check
  "WARNS, never refuses, for over-allocated context". D-001 ("an impossible config is rejected with numbers
  + a valid suggestion"), D-019 and P3 item 1 ("config validity at load (stop on invalid)") say rejected.
  The page follows the decisions: rejected, with `force_config` as the visible escape. If the plan's wording
  is the intended behaviour, the "Config validity check" section must be rewritten.
- **O3 - the Monitor's memory accounting has no phase.** No plan item or decision names the red context
  segment or the over-allocation notice; the only source is plan line 7. The page marks it "planned (P3)"
  because P3 is the memory phase (1.4.0, "the memory fix"). Confirm the phase, or name the item that owns it.
- **O4 - the 1.3.x hotfix line has no source but the plan's task text.** "The 1.3.x line keeps hotfixes on
  `release/1.3.x`" appears only at plan line 9. No decision or phase item states it, and the branch name
  `release/1.3.x` is not named in any source. Confirm the branch name before this page is published.
- **O5 - nothing links to the new page.** `README.md`'s docs nav (`README.md:66-77`) does not list it and no
  other doc references it. The plan names only `docs/UPGRADING-1.4.md`, so no nav edit was made. Recommend a
  follow-up that adds it to the nav (and to `docs/`'s index if one is added later).
- **O6 - the CHANGELOG section the intro quotes is not in this tree.** This branch's `CHANGELOG.md` is 1.3.10
  and has no `1.4.0-beta.1` section; the text was read from commit `23db32e5d8`, which is not an ancestor of
  HEAD. Re-check the intro's wording when that section lands on this branch.
- **O7 - two intro sentences are paraphrases, not quotes.** "1.4 is the rework of the engine and the server"
  summarises the CHANGELOG's "the 1.4 rework" plus the plan's scope; "It does not change how a model answers"
  states the CHANGELOG's "with no intended change in how a model answers" flatly. Both are flagged here so a
  reviewer can tighten them if the softer wording is wanted.

## Rules checked

No GPU, no engine build, no `nvidia-smi`; no path outside the worktree (the git common dir
`/data/llm/maya/.git` was not read or listed); relative paths only; no `cd`, no `git stash`, no
`pkill -f`/`pgrep -f`; nothing needed in `scratch/`; committed after each step with named files, never
`git add -A`; no attribution lines; no sub-agents; no questions asked; no test run and no test weakened.