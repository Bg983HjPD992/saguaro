"""serve/quality.py - the "Speed and accuracy" page's data (PLAN-settings-quality-page-1 item 3).

The speed/accuracy table (config/quality.toml, gated by tools/quality_check.py) joined with this server's
facts: per key, the value the run config's "settings" block holds (the schema's default where the block
leaves it out), where the key is set, and this server's card class - so the page shows the measurements
for this server's card class first.  Read-only: changing a value from the page is part 2, and nothing
here writes.

    GET /api/quality  ->  {"card_class": str | None, "settings": [...], "table_error": str | None}

The card class is what the telemetry's card names (the Monitor's own reading) say the box has; None when
no name matches a class the table measures (the page then lists every measurement).  A table that cannot
be read answers with table_error and no settings - the page says so; the file itself is the checker's
gate (tools/quality_check.py), not this module's.
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import settings_schema  # noqa: E402  (tools/settings_schema.py: the schema's defaults and the old forms)
from serve import models  # noqa: E402  (serve/models.py: the one reader of a run config)

QUALITY_PATH = ROOT / "config" / "quality.toml"

# The card classes config/quality.toml measures, and the card-name shapes (the telemetry's gpu_name, as
# the Monitor reads it: "Tesla P40", "AMD Radeon RX 9070 XT", several joined with " + ") that say them.
# The first card of the name that matches a class is this server's class; None when none matches.
CLASS_PATTERNS = (
    (re.compile(r"\bp40\b"), "Tesla P40 (sm_61)"),
    (re.compile(r"\b(?:9070|r9700|gfx1201)\b"), "RX 9070 XT (gfx1201)"),
    (re.compile(r"\bt4\b"), "Tesla T4 (sm_75)"),
)

_MISSING = object()          # (_walk's answer for a key that is not there)


def load_table(path=None) -> list:
    """config/quality.toml's [[setting]] rows; ValueError on a table that is not one (the endpoint says
    so in table_error; tools/quality_check.py is the gate on the file itself)."""
    path = Path(path) if path is not None else QUALITY_PATH
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ValueError(f"cannot read the quality table: {e}") from e
    rows = data.get("setting")
    if data.get("schema") != 1 or not isinstance(rows, list):
        raise ValueError("the quality table is not schema = 1 with [[setting]] rows")
    return rows


def card_class_of(gpu_name) -> str | None:
    """This server's card class from the card name(s) the telemetry reads, or None when no card matches
    a class the table measures (the page then lists every measurement, none first)."""
    if not gpu_name:
        return None
    for card in str(gpu_name).split("+"):
        low = card.strip().lower()
        for pattern, label in CLASS_PATTERNS:
            if pattern.search(low):
                return label
    return None


def _walk(block, key):
    """The value a dotted key names in a settings dict (turbo.level.drop), _MISSING when any part is
    not there - the raw block's shape, no validation (the start's is; this only reads)."""
    cur = block
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


def value_of(block, key, defaults):
    """(value, set): the run config's "settings" block's value for the dotted key and whether the block
    names it; the schema's default (settings_schema.defaults()' shape) where it does not - (None, False)
    when the schema gives the key no default either."""
    got = _walk(block if isinstance(block, dict) else {}, key)
    if got is not _MISSING:
        return got, True
    want = _walk(defaults if isinstance(defaults, dict) else {}, key)
    return (None if want is _MISSING else want), False


def where_to_set(key, schema) -> str:
    """Where the key is set, in words: the config's "settings" block, and the old forms the schema names
    for it (settings_schema.where_to_set) when it names any - the plan's "this part only shows where to
    set it"."""
    where = f'the config\'s "settings" block ("{key}")'
    if schema is not None:
        forms = settings_schema.where_to_set(key.split(".")[0], schema)
        if forms:
            where += f" - or {forms}"
    return where


def info(svc) -> dict:
    """The page's answer for this server: the table, each key's value in the run config's "settings"
    block (or the schema's default), where to set it, and the card class the telemetry reads.  A server
    with no run config shows every key at its default; nothing here writes."""
    out = {"card_class": None, "settings": [], "table_error": None}
    try:
        rows = load_table()
    except ValueError as e:
        out["table_error"] = str(e)
        rows = []
    try:
        schema = settings_schema.load_schema()
        defaults = settings_schema.defaults(schema)
    except ValueError:                   # (settings_schema.SettingsError is one; a schema that cannot be
        schema, defaults = None, {}      #  read: the defaults ride the table's own)
    cfg = models.read(Path(svc.config_path)) if getattr(svc, "config_path", None) else {}
    block = cfg.get("settings")
    if not isinstance(block, dict):
        block = {}
    for row in rows:
        key = row.get("key")
        if not isinstance(key, str) or not key:
            continue
        value, set_ = value_of(block, key, defaults)
        out["settings"].append({"key": key, "kind": row.get("kind"), "doc": row.get("doc"),
                                "default": row.get("default"), "value": value, "set": set_,
                                "where": where_to_set(key, schema), "measured": row.get("measured") or []})
    gpu_name = None
    tel = getattr(svc, "telemetry", None)
    if tel is not None:
        try:
            gpu_name = (tel.snapshot().get("static") or {}).get("gpu_name")
        except Exception:   # noqa: BLE001  - a telemetry hiccup must not decide the page
            gpu_name = None
    out["card_class"] = card_class_of(gpu_name)
    return out