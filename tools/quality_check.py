#!/usr/bin/env python3
"""tools/quality_check.py - config/quality.toml against config/settings.toml (PLAN-settings-quality-page-1 item 2).

The speed/accuracy table the app's page reads (serve/quality.py -> GET /api/quality -> serve/web/quality.js)
holds a number per setting per card class; a number without its source, or a key that is not a setting,
or a schema setting that trades answers with no row is how the page would lie.  This checker is the gate:

  * the table parses (schema = 1, only the schema and setting tables);
  * every [[setting]] row carries key, kind ("rounding" | "turbo"), doc and default, and no key twice;
  * every key exists in config/settings.toml (dotted paths walk the schema's fields);
  * every default equals the schema's own default (the two files cannot drift);
  * every measured row carries card, model, speed, kl, floor_kl, date and source, each a non-empty
    string (note is optional) - and the source names a file that exists under docs/ or bench/results/,
    or CHANGELOG.md itself (the plan's three sources; nothing else feeds the page);
  * every rounding/turbo setting of the schema has a row, with the kind below (REQUIRED).

    python3 tools/quality_check.py              (exit 0 clean, 1 with problems; each problem one line)
    python3 tools/quality_check.py --quality F --settings F   (check other files; the tests use this)

CPU only, no engine, no GPU: it reads the two files and the source paths they name.
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import settings_schema  # noqa: E402  (tools/settings_schema.py: the schema's loader and defaults)

QUALITY_PATH = ROOT / "config" / "quality.toml"
KINDS = ("rounding", "turbo")
MEASURED_FIELDS = ("card", "model", "speed", "kl", "floor_kl", "date", "source")
# The plan's three sources for a number: docs/, bench/results/ and CHANGELOG.md.  A measured row's
# source names one of them (the file before the first comma must exist and live under one).
SOURCE_FILES = ("CHANGELOG.md",)
SOURCE_DIRS = ("docs/", "bench/results/")
_MISSING = object()          # (_walk_defaults's answer for a key the schema gives no default for)

# The rounding and Turbo settings of the schema that must carry a row (the plan's third check: "every
# rounding/turbo setting in the schema has a row").  The list is the definition: a setting is here when
# its own schema doc (or the doc it documents) says the answers can differ with it on, or it is one of
# the Turbo mode's keys.  A setting added to config/settings.toml that trades answers means adding it
# here (and its row to config/quality.toml); tools/test_quality_check.py pins every key against the
# schema.  The plan's other names ("sm61_pattn_scores", the TC/dp4a and draft-threshold paths) are not
# schema settings - see config/quality.toml's header and REPORT-settings-quality-page-1.md.
REQUIRED = (
    ("p40_expert", "rounding"),           # "not token-identical to SAGUARO_SM61_EXPERT_GRP=0's"
    ("sm61_dense_mmq", "rounding"),       # "Not token-identical: the activations round to q8_1"
    ("sm61_dense_mmq_skip", "rounding"),  # "the review's KL arms" (the sm_61 int8 MMQ)
    ("prefill_mmq_skip", "rounding"),     # "the review's KL arms" (the HIP prompt MMQ)
    ("drafting", "rounding"),             # docs/USING.md: near-identical, not bit-identical (near-ties flip)
    ("mtp", "rounding"),                  # the QFN draft layer's switch: the same trade as drafting
    ("turbo.available", "turbo"),         # the mode's gate (not a shortcut, but a Turbo key)
    ("turbo.level.drop", "turbo"),        # the knowledge-losing shortcut
    ("turbo.level.skip", "turbo"),        # the knowledge-losing shortcut
)


def load_quality(path=None) -> dict:
    """config/quality.toml as a dict; ValueError on a file that is not one (the message says which)."""
    path = Path(path) if path is not None else QUALITY_PATH
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ValueError(f"{path}: cannot read the quality table: {e}") from e
    where = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
    version = data.get("schema")
    if version != 1:
        raise ValueError(f"{where}: unsupported quality schema version {version!r} (this checker reads schema = 1)")
    unexpected = sorted(set(data) - {"schema", "setting"})
    if unexpected:
        raise ValueError(f"{where}: unexpected top-level tables {unexpected} (expected 'setting')")
    rows = data.get("setting")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{where}: no [[setting]] rows")
    return data


def _walk_schema(key: str, schema: dict):
    """The schema entry a dotted key names (turbo.level.drop -> settings.turbo's fields' level's fields'
    drop); None when any part is not in the schema."""
    parts = key.split(".")
    entry = schema.get(parts[0])
    for part in parts[1:]:
        if entry is None or entry.get("type") != "table":
            return None
        entry = (entry.get("fields") or {}).get(part)
    return entry


def _walk_defaults(key: str, defaults: dict):
    """The schema's default a dotted key resolves to (settings_schema.defaults()' shape); _MISSING when
    the schema gives the key no default."""
    cur = defaults
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


def _source_problem(row: dict, where: str, root: Path):
    """One problem string when a measured row's source is not one of the plan's three files, else None."""
    source = row.get("source")
    if not isinstance(source, str) or not source.strip():
        return f"{where}: the measured row has no source"
    first = source.split(",", 1)[0].strip()
    if first not in SOURCE_FILES and not any(first.startswith(d) for d in SOURCE_DIRS):
        return (f"{where}: the source {first!r} is not one of the plan's sources "
                f"(CHANGELOG.md, docs/..., bench/results/...)")
    if not (root / first).is_file():
        return f"{where}: the source names {first!r}, which does not exist"
    return None


def check(quality=None, schema=None, root: Path = ROOT) -> list:
    """Every problem in the table, as one line each; [] when it is clean.  `quality` is load_quality's
    dict (None: the shipped file), `schema` settings_schema.load_schema()'s (None: the shipped one)."""
    problems: list = []
    if quality is None:
        try:
            quality = load_quality(root / "config" / "quality.toml")
        except ValueError as e:
            return [str(e)]
    try:
        schema = settings_schema.load_schema() if schema is None else schema
    except ValueError as e:
        return [f"the settings schema cannot be read: {e}"]
    defaults = settings_schema.defaults(schema)

    rows = quality.get("setting") or []
    seen: dict = {}
    for i, row in enumerate(rows):
        where = f"setting #{i + 1}"
        key = row.get("key")
        if not isinstance(key, str) or not key.strip():
            problems.append(f"{where}: no key")
            continue
        where = f"setting {key!r}"
        if key in seen:
            problems.append(f"{where}: more than one row")
            continue
        seen[key] = row
        kind = row.get("kind")
        if kind not in KINDS:
            problems.append(f"{where}: kind {kind!r} (one of {KINDS})")
        if not isinstance(row.get("doc"), str) or not row["doc"].strip():
            problems.append(f"{where}: no doc sentence")
        if "default" not in row:
            problems.append(f"{where}: no default")
        if _walk_schema(key, schema) is None:
            problems.append(f"{where}: the key is not in config/settings.toml")
        else:
            want = _walk_defaults(key, defaults)
            if want is _MISSING:
                problems.append(f"{where}: the schema gives no default for the key")
            elif row.get("default") != want:
                problems.append(f"{where}: the default {row.get('default')!r} is not the schema's {want!r}")
        measured = row.get("measured")
        if measured is None:
            continue
        if not isinstance(measured, list):
            problems.append(f"{where}: measured is not a list of rows")
            continue
        for j, m in enumerate(measured):
            mwhere = f"{where}, measured #{j + 1}"
            if not isinstance(m, dict):
                problems.append(f"{mwhere}: not a table")
                continue
            for field in MEASURED_FIELDS:
                value = m.get(field)
                if not isinstance(value, str) or not value.strip():
                    problems.append(f"{mwhere}: {field} is missing or empty")
            if "note" in m and not isinstance(m["note"], str):
                problems.append(f"{mwhere}: note is not a string")
            problem = _source_problem(m, mwhere, root)
            if problem:
                problems.append(problem)

    for key, kind in REQUIRED:
        row = seen.get(key)
        if row is None:
            problems.append(f"the schema's {kind} setting {key!r} has no row")
        elif row.get("kind") != kind:
            problems.append(f"the row for {key!r} is kind {row.get('kind')!r}; the schema's {kind} setting wants {kind!r}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="check config/quality.toml against config/settings.toml")
    ap.add_argument("--quality", help="the quality table to check (default: config/quality.toml)")
    ap.add_argument("--settings", help="the settings schema to check against (default: config/settings.toml)")
    args = ap.parse_args(argv)
    try:
        quality = load_quality(args.quality)
    except ValueError as e:
        print(f"FAIL: {e}")
        return 1
    schema = None
    if args.settings:
        try:
            schema = settings_schema.load_schema(args.settings)
        except ValueError as e:
            print(f"FAIL: the settings schema cannot be read: {e}")
            return 1
    problems = check(quality, schema)
    for p in problems:
        print(f"FAIL: {p}")
    if problems:
        return 1
    print(f"OK: {args.quality or 'config/quality.toml'} - every row keyed, sourced and complete "
          f"({len(quality.get('setting') or [])} settings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())