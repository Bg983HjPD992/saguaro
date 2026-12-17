"""tools/machine_profile.py - the machine tuning profile (CFG-6, ARCH 4.2; D-024/r2-Q7, S-16).

One calibration driver writes one file per machine - `var/tuning/<device-key>.toml` - and the engine's
load reads it beside the compiled tuning row: the box's own measurement wins over the compiled row
(D-024), within guardrails and a precedence:

  - exact choices only (D-024, ARCH 4.2): a row names tuning fields - tiles, rows, threads, pipeline
    depth, worker count - and never a lossy feature (DET-6/Turbo) and never a field that could change a
    result; a row naming anything else is rejected with one log line, the rest still applies;
  - evidence per entry (D-024): the measured numbers, the date and the build stamp;
  - precedence (CFG-4; PLAN-p11-calib-profile step 2): compiled tuning row < machine profile < the
    config's own overrides - its args' flags and the environment's keys - and the load line names each
    value's source.

The schema is ARCH 4.2's, versioned:

    schema = 1
    device  = { key = "nv:1eb8", name = "...", driver_major = 580, host_cpu = "..." }
    made_by = { tool = "saguaro calibrate 1.4.0", date = "2026-12-20", build_stamp = "..." }
    [[row]]
    family = "qfn"
    quant = "UD-Q4_K_XL"
    values   = { pcie_frac = 0.2, spec_min_p = 0.7 }
    evidence = { solo = 78.9, gain = 0.021, date = "...", build_stamp = "..." }

Validity is keyed on the build stamp (PLAN-p11-calib-profile step 1: "a stale build stamp = ignored with
one log line"; D-024: "a profile from another build/driver ignored and logged"): a profile whose
`made_by.build_stamp` is not this engine's stamp is ignored with one line until `saguaro calibrate`
runs again; where no stamp is readable here the profile's stamp is not compared, with one line.  (CFG-6
/ S-16's tuning-ABI rule - the hash gen_tuning_table.py mints with the tables - supersedes this once
the generator mints one; it deliberately mints nothing today.)

The writer is tools/calibrate.py (QFN's calibration driver, through its run()); the reader is
serve/qfn_engine.py's engine_args (the engine's load).  The device key is probed from sysfs/procfs
alone - never nvidia-smi, never the cards - so both halves work on a CPU-only host; the key's colons
stay in the file and out of the file name (`profile_path`: Windows filenames carry no colon).  A plain
stdlib module (tomllib) with no serve/ or engine import, on the tools/ path serve/server.py, saguaro.py
and setup.py already carry (tools/settings_schema.py's pattern).  CPU only.
"""
from __future__ import annotations

import os
import re
import statistics
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1
PROFILE_DIR = ROOT / "var" / "tuning"          # CFG-6: var/tuning/<device-key>.toml (var/ is git-ignored)
DRM_DIR = "/sys/class/drm"                     # the card set's identity, read from sysfs alone
FAMILY = "qfn"                                 # the engine family this item's driver calibrates

# The guardrail's field sets (D-024, CFG-6, ARCH 4.2): per engine family, the exact-choice tuning fields
# a profile row may name - tiles, rows, threads, pipeline depth, worker count and the engine's own
# split/IO knobs, none of them lossy (DET-6) and none of them a result change.  A row naming anything
# else is rejected with one log line, the rest still applies.
CALIBRATABLE = {
    "qfn": ("pcie_frac", "spec_min_p", "cpu_workers", "prefill_pipe"),
}
# Named for the rejection lines: the lossy mode's keys (DET-6, D-034) and other fields a hand-written
# profile might carry that are not tuning fields at all.
LOSSY = ("turbo", "turbo_drop", "turbo_skip", "fast", "lossy", "draft", "dflash", "dspark", "mtp")

# The four calibratable fields (tools/calibrate.py sweeps exactly these): field -> (the engine's flag,
# the environment key the engine itself reads as the flag's fallback, the compiled tuning row's value).
# The compiled row mirrors tools/calibrate.py's DEFAULTS - the product defaults the driver measures
# against: setup's 0.5 draft floor, and the engine's own choice for the PCIe share and the worker
# count (None).  prefill_pipe's env fallback is the engine's own (engines/qfn/src/prefill/prefill.cpp).
FIELDS = {
    "pcie_frac": ("--pcie-frac", None, None),
    "spec_min_p": ("--spec-min-p", None, 0.5),
    "cpu_workers": ("--pool-workers", None, None),
    "prefill_pipe": ("--prefill-pipe", "SAGUARO_PREFILL_PIPE", None),
}
COMPILED = {field: spec[2] for field, spec in FIELDS.items()}
# The driver's settings keys -> the profile's field names (values keep the measurement's own numbers).
SETTINGS_TO_FIELDS = {"--pcie-frac": "pcie_frac", "--spec-min-p": "spec_min_p",
                      "--pool-workers": "cpu_workers", "--prefill-pipe": "prefill_pipe"}


def number(v):
    """A measured setting's value as the profile carries it: "500" -> 500, "0.20" -> 0.2, a number stays
    one, anything else ("auto", a word) the string.  (The int attempt is for strings only - int(0.55)
    would truncate.)"""
    if isinstance(v, bool) or v is None or isinstance(v, (int, float)):
        return v
    try:
        return int(v)
    except (TypeError, ValueError):
        pass
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


def fmt(v) -> str:
    """A profile value as the engine's arg text: 3 stays "3", 0.35 "0.35", 1536.0 "1536"."""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e15:
            return str(int(v))
        return repr(v)
    return str(v)


def quant_of(cfg: dict) -> str:
    """The model a row is keyed on: the installer record's quant, else the config's model name."""
    inst = (cfg or {}).get("installer") or {}
    for k in ("quant", "qwen_quant", "ds4_quant", "mm3_quant"):
        if inst.get(k):
            return str(inst[k])
    return str((cfg or {}).get("model_name") or "unknown")


def _median(rates) -> float:
    out = [float(x) for x in (rates or []) if x]
    return statistics.median(out) if out else 0.0


def _gain(solo, own):
    """The chosen settings' speed over the baseline's, as the load line's "+x %" (D-024); None when
    either side did not measure."""
    if solo and own and own > 0:
        return round(float(solo) / float(own) - 1.0, 4)
    return None


def _reason(field) -> str:
    """Why the guardrail does not admit a field (D-024: exact choices only - never lossy, never a result
    change; ARCH 4.2: tiles, rows, threads, pipeline depth, worker count, bit-identical variants)."""
    if field in LOSSY:
        return "lossy (DET-6): a profile never carries a Turbo feature"
    return "a non-tuning field"


# ---- the device block: the card set's key, probed from sysfs/procfs alone --------------------------------

def drm_nvidia_cards(path: str = DRM_DIR) -> list:
    """(vendor, device) of every NVIDIA card the DRM sysfs shows - CPU-only identity facts, no driver
    loaded, no nvidia-smi.  Empty where sysfs shows none (a container, Windows, WSL2)."""
    out = []
    base = Path(path)
    if not base.is_dir():
        return out
    for card in sorted(p for p in base.iterdir() if re.fullmatch(r"card\d+", p.name)):
        dev = card / "device"
        try:
            vendor = (dev / "vendor").read_text().strip()
            device = (dev / "device").read_text().strip()
        except OSError:
            continue
        if vendor.lower() == "0x10de":
            out.append((vendor.lower(), device.lower()))
    return out


def device_key(*, drm: str = DRM_DIR, probe: bool = True, say=None) -> str:
    """The card set's key - the profile is per card set (PLAN-p11-calib-profile step 1): the sysfs
    vendor/device ids, one unique id "nv:1eb8", the same id twice "nv:1eb8x2", mixed ids sorted and
    joined "nv:1eb8+2236".  No card visible (a container, Windows, WSL2): "unknown" - the file is still
    keyed on it, and `say` (the writer's) says once that the identity was synthesized."""
    cards = drm_nvidia_cards(drm) if probe else []
    if not cards:
        if say is not None:
            say("  device identity synthesized (unknown): no NVIDIA card in sysfs; the profile is keyed "
                "on it - on the calibrated machine the key names the card set")
        return "unknown"
    counts: dict = {}
    for _vendor, dev in cards:
        dev = dev[2:] if dev.startswith("0x") else dev
        counts[dev] = counts.get(dev, 0) + 1
    parts = [dev if n == 1 else f"{dev}x{n}" for dev, n in sorted(counts.items())]
    return "nv:" + "+".join(parts)


def driver_major(text: str | None = None, path: str = "/proc/driver/nvidia/version") -> int | None:
    """The NVIDIA driver's major version, read from procfs (no nvidia-smi, no card touched); recorded in
    the device block for bug reports (the plan keys validity on the build stamp alone).  None where there
    is no such file (a non-CUDA host, a container without the driver)."""
    if text is None:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
    m = re.search(r"Kernel Module\s+(\d+)", text)
    return int(m.group(1)) if m else None


def host_cpu(path: str = "/proc/cpuinfo") -> str:
    """The host CPU's name, read from procfs (fallback: platform's own); "unknown" where neither has one."""
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    import platform
    return platform.processor() or "unknown"


def stamp_of(exe=None) -> str | None:
    """The engine's build stamp (BLD-2) through tools/build_stamp.py's own reader: the <target>.stamp
    record beside the binary.  None: no engine named, or no stamp record there - a profile's stamp is
    then not compared at the load (validate_profile), with one line."""
    if not exe:
        return None
    try:
        if str(ROOT / "tools") not in sys.path:
            sys.path.insert(0, str(ROOT / "tools"))
        import build_stamp as BS
        rec = BS.stamp_record_for(Path(str(exe)))
        return str(rec.get("stamp")) if rec and rec.get("stamp") else None
    except Exception:                                     # noqa: BLE001 - a stamp probe never fails a run
        return None


def tool_version() -> str:
    """The tree's version (VERSION), for the made_by block's tool name."""
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip() or "unknown"
    except OSError:
        return "unknown"


def device_block(cfg: dict | None = None, *, key: str | None = None, name: str | None = None,
                 driver_major_: int | None = None, host_cpu_: str | None = None, probe: bool = True,
                 say=None) -> dict:
    """The profile's device block (ARCH 4.2): an explicit argument wins, then the config's own "device"
    block, then the CPU-only probes.  `say` (the writer's) hears the synthesized-key line."""
    cfg = cfg or {}
    own = cfg.get("device") or {}
    key = key or own.get("key") or device_key(probe=probe, say=say)
    name = name or own.get("name") or "unknown"
    dmaj = driver_major_ if driver_major_ is not None else own.get("driver_major")
    if dmaj is None and probe:
        dmaj = driver_major()
    cpu = host_cpu_ or own.get("host_cpu") or (host_cpu() if probe else "unknown")
    return {"key": key, "name": name, "driver_major": dmaj, "host_cpu": cpu}


def made_by(*, date: str | None = None, build_stamp: str | None = None) -> dict:
    """The profile's made_by block (ARCH 4.2): the tool, the date and the build stamp the validity is
    keyed on (this plan's rule); "none" where no stamp was readable."""
    return {"tool": f"saguaro calibrate {tool_version()}", "date": date or time.strftime("%Y-%m-%d"),
            "build_stamp": build_stamp or "none"}


# ---- the writer: tools/calibrate.py's winners -> the file ------------------------------------------------

def rows_for_qfn(cfg: dict, result: dict, *, date: str | None = None,
                 build_stamp: str | None = None) -> tuple:
    """The qfn row this measurement's winners make, and the one-line-per-item notes the driver prints
    beside them (guardrail rejections).  The row holds the settings the driver would have written into
    the config's args - and only the exact-choice fields CALIBRATABLE names: a value the guardrail
    rejects (a lossy key, a non-tuning field) is left out with one line, the rest still applies
    (ARCH 4.2, D-024).  No winners: no row (the compiled defaults are already the fastest here)."""
    values, rejected = {}, []
    for key, raw in (result.get("settings") or {}).items():
        field = SETTINGS_TO_FIELDS.get(key)
        bare = key[2:] if key.startswith("--") else key
        if field is None or field not in CALIBRATABLE[FAMILY]:
            rejected.append(f"{key}: not an exact-choice field "
                            f"({_reason(bare if bare in LOSSY else field or key)}): rejected, the rest "
                            "still applies (D-024)")
            continue
        values[field] = number(raw)
    if not values:
        return [], rejected
    evidence = {"solo": (result.get("report") or {}).get("tok_s"), "gain": _gain_of(result),
                "date": date or time.strftime("%Y-%m-%d"), "build_stamp": build_stamp or "none"}
    row = {"family": FAMILY, "quant": quant_of(cfg), "values": values,
           "evidence": {k: v for k, v in evidence.items() if v is not None}}
    return [row], rejected


def _gain_of(result) -> float | None:
    """The chosen (pcie_frac, spec_min_p) pair's speed over the product default's, from the interleaved
    re-measurement the driver already made (report.confirm), or None when it measured none or the pair
    IS the default (then the gain belongs to another field, and none is claimed).  The confirm keys are
    the floats' own reprs ("0.2/0.7"), as measure() wrote them; the settings are the same floats
    formatted "0.20" - both sides go through number() so they meet."""
    rep = result.get("report") or {}
    confirm, dflt = rep.get("confirm") or {}, rep.get("default") or {}
    solo = rep.get("tok_s")
    if not confirm or not solo:
        return None
    settings = result.get("settings") or {}
    pcie = number(settings.get("--pcie-frac", dflt.get("pcie_frac")))
    minp = number(settings.get("--spec-min-p", dflt.get("spec_min_p")))
    c_key, d_key = f"{pcie}/{minp}", f"{number(dflt.get('pcie_frac'))}/{number(dflt.get('spec_min_p'))}"
    if c_key == d_key or c_key not in confirm or d_key not in confirm:
        return None
    return _gain(_median(confirm[c_key]), _median(confirm[d_key]))


def profile_path(directory, key: str) -> Path:
    """The profile file of a device key: the key's colons become underscores in the file NAME (Windows
    filenames carry none); the key itself is kept in the file's device block."""
    return Path(directory) / (str(key).replace(":", "_") + ".toml")


def _toml_str(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _toml_key(k) -> str:
    return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else _toml_str(k)


def _toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    return _toml_str(v)


def _inline(d: dict) -> str:
    items = [f"{_toml_key(k)} = {_toml_value(v)}" for k, v in d.items() if v is not None]
    return "{ " + ", ".join(items) + " }"


def render(device: dict, made_by_: dict, rows: list) -> str:
    """The profile's TOML text (ARCH 4.2's shape): deterministic - the device and made_by blocks' own
    order, the rows sorted by (family, quant), each row's values and evidence in insertion order.  A row
    with no values is not rendered (its (family, quant) is the writer's replacement's business)."""
    out = ["# The machine tuning profile - written by tools/calibrate.py (CFG-6, ARCH 4.2).",
           "# The engine's load reads it beside the compiled tuning row: exact choices only, evidence",
           "# per entry; a stale build stamp ignores it with one line until `saguaro calibrate` runs",
           "# again (D-024; PLAN-p11-calib-profile).  Do not edit by hand: promotion into the compiled",
           "# tables is a reviewed edit.",
           f"schema = {SCHEMA}",
           f"device = {_inline({k: device.get(k) for k in ('key', 'name', 'driver_major', 'host_cpu')})}",
           f"made_by = {_inline({k: made_by_.get(k) for k in ('tool', 'date', 'build_stamp')})}"]
    for row in sorted((r for r in rows if r.get("values")), key=lambda r: (str(r.get("family")), str(r.get("quant")))):
        out += ["", "[[row]]", f"family = {_toml_str(row.get('family', ''))}",
                f"quant = {_toml_str(row.get('quant', ''))}",
                f"values = {_inline(row.get('values') or {})}",
                f"evidence = {_inline(row.get('evidence') or {})}"]
    return "\n".join(out) + "\n"


def load_profile(path) -> dict | None:
    """A profile file as data, or None where it is missing, unreadable or not TOML of schema 1 (the
    caller says which in one line; the writer starts fresh, the load ignores it)."""
    try:
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        return None
    return data if isinstance(data, dict) and data.get("schema") == SCHEMA else None


def write_profile(directory, device: dict, made_by_: dict, rows: list, *, say=print,
                  build_stamp_cur: str | None = None, replaces=None) -> Path:
    """Write (or update) this machine's profile: the new rows replace the file's rows of the same
    (family, quant) - `replaces` names further (family, quant) keys this calibration owns that carry no
    row any more (a measurement that kept no winner REMOVES the old row: the compiled defaults are the
    fastest here) - and the others are kept, but only the ones that pass the same guardrails and the
    same build stamp a load applies (a row a load would reject never survives a rewrite).  An unreadable
    or stale file is replaced, with one line.  Atomic: a half-written profile is never what a load
    finds."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = profile_path(directory, device["key"])
    replaced = {(r.get("family"), r.get("quant")) for r in rows} | {tuple(k) for k in (replaces or ())}
    old = load_profile(path)
    keep = []
    if old is not None:
        _usable, kept, lines = validate_profile(old, build_stamp_cur=build_stamp_cur, path=str(path))
        for line in lines:
            say(f"  {line}")
        keep = [r for r in kept if (r.get("family"), r.get("quant")) not in replaced]
    elif path.exists():
        say(f"  {path}: not a readable schema-{SCHEMA} profile: it is replaced by this calibration")
    text = render(device, made_by_, keep + list(rows))
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)
    return path


def write_machine_profile(cfg: dict, result: dict, *, directory=None, exe=None, say=print, probe: bool = True,
                          stamp=None, key: str | None = None) -> Path | None:
    """The calibration driver's write (PLAN-p11-calib-profile step 1): this measurement's winners to
    `var/tuning/<device-key>.toml` (or `directory` - the tests' seam; `key` names the card set instead
    of probing).  The engine's build stamp goes into made_by and the evidence (`stamp` overrides the
    probe - the seam; else tools/build_stamp.py's reader on `exe` or the config's).  None when there
    were no winners and no file to correct: nothing is created for a machine whose compiled defaults
    already win."""
    cur = stamp if stamp is not None else stamp_of(exe or cfg.get("exe"))
    rows, notes = rows_for_qfn(cfg, result, build_stamp=cur)
    for note in notes:
        say(f"  {note}")
    directory = Path(directory) if directory is not None else PROFILE_DIR
    device = device_block(cfg, key=key, probe=probe, say=say)
    path = profile_path(directory, device["key"])
    if not rows and not path.exists():
        say("  no winners: the compiled defaults are already the fastest here - no profile written")
        return None
    return write_profile(directory, device, made_by(build_stamp=cur), rows, say=say, build_stamp_cur=cur,
                         replaces={(FAMILY, quant_of(cfg))})


# ---- the reader: the load's validate + resolve (PLAN-p11-calib-profile steps 2-3) --------------------------

def validate_profile(data: dict | None, *, build_stamp_cur: str | None = None,
                     path=None) -> tuple:
    """(usable, kept rows, one-line-per-item notes): whether this engine may use a parsed profile, which
    of its rows survive the guardrails, and the lines the load logs (CFG-6, D-024; this plan's validity
    rule: the build stamp).

    The file is ignored - with one line - when it is not a schema-1 profile, when its device block
    carries no key, or when its `made_by.build_stamp` is not this engine's stamp (a stale build stamp =
    ignored with one log line, until re-calibrated).  Where no stamp is readable here
    (`build_stamp_cur` None) the profile's stamp is not compared, with one line.  A row naming a family
    the guardrails do not know, or a field they do not admit - a lossy key (DET-6), a non-tuning field -
    is rejected with one line; the rest still applies (ARCH 4.2)."""
    if data is None:
        return False, [], [f"{path or 'the profile'}: missing or not a schema-{SCHEMA} profile: ignored"]
    if data.get("schema") != SCHEMA:
        return False, [], [f"{path or 'the profile'}: schema {data.get('schema')!r} is not {SCHEMA}: "
                           "ignored until re-calibrated (CFG-6)"]
    device = data.get("device") or {}
    if not device.get("key"):
        return False, [], [f"profile of {device.get('name') or '?'}: no device key: ignored"]
    lines: list = []
    want = (data.get("made_by") or {}).get("build_stamp")
    if build_stamp_cur is None:
        lines.append(f"profile {device['key']}: no build stamp readable here: the profile's stamp "
                     f"({want!r}) is not compared")
    elif want != build_stamp_cur:
        return False, [], [f"profile {device['key']}: build stamp {want!r} is not this engine's "
                           f"{build_stamp_cur!r}: ignored with one line until re-calibrated"]
    kept = []
    for row in data.get("row") or []:
        family = row.get("family")
        fields = row.get("values") or {}
        if family not in CALIBRATABLE:
            lines.append(f"profile {device['key']}: row family {family!r} is not a known engine family: "
                         "rejected, the rest still applies")
            continue
        bad = [k for k in fields if k in LOSSY or k not in CALIBRATABLE[family]]
        if bad:
            lines.append(f"profile {device['key']}: row {family}/{row.get('quant')}: "
                         + "; ".join(f"{k} ({_reason(k)})" for k in bad)
                         + " - rejected, the rest still applies (D-024)")
            continue
        kept.append(row)
    return True, kept, lines


def ignore_machine_profile(cfg: dict) -> bool:
    """CFG-6's off switch (config/settings.toml's ignore_machine_profile): the config's own key or its
    "settings" block.  The release gate sets it, so a gate result is the compiled defaults'."""
    cfg = cfg or {}
    if cfg.get("ignore_machine_profile") is True:
        return True
    return bool(((cfg.get("settings") or {}).get("ignore_machine_profile")) is True)


def resolve(compiled: dict, profile_values: dict | None, overrides: dict) -> tuple:
    """(values, sources) per field, most specific wins (CFG-4's order, this item's three tiers): the
    overrides - what the config's args and the environment already name - win, then the machine profile,
    then the compiled tuning row (D-024/r2-Q7: the machine profile wins over the compiled row)."""
    values, sources = {}, {}
    for field in FIELDS:
        if field in overrides:
            values[field], sources[field] = overrides[field], "override"
        elif profile_values and profile_values.get(field) is not None:
            values[field], sources[field] = profile_values[field], "profile"
        else:
            values[field], sources[field] = compiled.get(field), "compiled"
    return values, sources


def _arg_value(args: list, flag: str):
    """The engine argument list's value for `flag` (tools/calibrate.py's arg_value, here so the reader
    needs no import from the writer)."""
    return args[args.index(flag) + 1] if flag in args and args.index(flag) + 1 < len(args) else None


def overrides_of(args: list, env: dict) -> tuple:
    """What the config's args and the environment already name for a profile field - the override tier
    above the profile (CFG-4): {field: value} and {field: "config" or "env"} for the load line.  The
    args' flags are the config's own record (the calibration writes winners there); the env names are
    the engine's own fallbacks (SAGUARO_PREFILL_PIPE beside --prefill-pipe)."""
    over, where = {}, {}
    for field, (flag, _env_name, _compiled) in FIELDS.items():
        v = _arg_value(args, flag)
        if v is not None:
            over[field], where[field] = number(v), "config"
    for field, (flag, env_name, _compiled) in FIELDS.items():
        if field in over or not env_name:
            continue
        v = env.get(env_name)
        if v is not None:
            over[field], where[field] = number(v), "env"
    return over, where


def _tuning_line(field, value, *, compiled, evidence, override=None) -> str:
    """The load line for one field (D-024: "the load line names each override (value, compiled value,
    date, gain)"; ARCH 4.2's shape):  prefill_pipe=1536 (compiled 1024; profile 2026-12-20, +2.1 %)."""
    c = "the engine's own" if compiled is None else fmt(compiled)
    date = evidence.get("date") or "?"
    if override:
        return f"{field}={fmt(value)} ({override}; profile {date} not applied)"
    gain = evidence.get("gain")
    g = f", +{float(gain) * 100:.1f} %" if isinstance(gain, (int, float)) and not isinstance(gain, bool) else ""
    return f"{field}={fmt(value)} (compiled {c}; profile {date}{g})"


def tuning_args(cfg: dict, args: list, *, directory=None, key: str | None = None, environ=None, exe=None,
                stamp=None, say=print, probe: bool = True, repeatable: bool = False) -> list:
    """The engine's args with this machine's tuning profile applied at load (PLAN-p11-calib-profile step
    2): after the compiled tuning row and before the config's own overrides, each value the profile sets
    said with its source.  The profile's values ride the args channel - the flags the engine reads - and
    a value the config's args or the environment already names is left to it (the override tier wins).
    Nothing is written and nothing is said when there is no profile file for this machine's card set.
    `ignore_machine_profile` (CFG-6's off switch) and the --repeatable mode (which pins what the profile
    would move, and whose own lines say so) turn the whole thing off.  Returns a new list."""
    cfg = cfg or {}
    directory = Path(directory) if directory is not None else PROFILE_DIR
    k = key or device_key(probe=probe)
    path = profile_path(directory, k)
    if ignore_machine_profile(cfg):
        if path.is_file():
            say("[saguaro] machine profile: ignored (ignore_machine_profile: the compiled defaults run)")
        return list(args)
    if repeatable:
        return list(args)
    if not path.is_file():
        return list(args)
    cur = stamp if stamp is not None else stamp_of(exe if exe is not None else cfg.get("exe"))
    ok, rows, lines = validate_profile(load_profile(path), build_stamp_cur=cur, path=str(path))
    for line in lines:
        say(f"[saguaro] machine profile: {line}")
    if not ok:
        return list(args)
    row = next((r for r in rows if r.get("family") == FAMILY and r.get("quant") == quant_of(cfg)), None)
    if row is None:
        return list(args)
    env = dict(os.environ) if environ is None else dict(environ)
    env.update(cfg.get("env") or {})
    over, where = overrides_of(args, env)
    values, sources = resolve(COMPILED, row.get("values") or {}, over)
    evidence = row.get("evidence") or {}
    out = list(args)
    for field in row.get("values") or {}:
        if field not in FIELDS or values.get(field) is None:
            continue
        if sources[field] == "profile":
            out += [FIELDS[field][0], fmt(values[field])]
            say("[saguaro] tuning: " + _tuning_line(field, values[field], compiled=COMPILED[field],
                                                    evidence=evidence))
        else:
            say("[saguaro] tuning: " + _tuning_line(field, values[field], compiled=COMPILED[field],
                                                    evidence=evidence, override=where.get(field, "config")))
    return out