#!/usr/bin/env python3
"""tools/saguaro/rename_folders.py - the header folders carry our name.

    python3 tools/saguaro/rename_folders.py            # move the folders, rewrite every path that names them
    python3 tools/saguaro/rename_folders.py --check    # exit 1 while a tracked file still names an old folder

include/maya -> include/saguaro; engines/qfn/{,metal/}include/strata -> .../saguaro_qfn.  Two names, not one: 67 headers exist in
both trees with different contents, and the QFN build searches both include roots.  Paths only: namespaces, the pack
format's names and tools/strata/ stay.  Idempotent: a branch on the old names runs it once before it merges.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOVES = (("include/maya", "include/saguaro"),
         ("engines/qfn/include/strata", "engines/qfn/include/saguaro_qfn"),
         ("engines/qfn/metal/include/strata", "engines/qfn/metal/include/saguaro_qfn"))
SUBS = ("artifact|conv|core|exec|gpu|hip_compat|kernels|mem|model|ngram|obs|plan|platform|prefill|program|sched|serve|spec|"
        "sycl_compat|turbo")
RULES = ((re.compile(r"\binclude/maya\b"), "include/saguaro"),
         (re.compile(r"\binclude/strata\b"), "include/saguaro_qfn"),
         (re.compile(rf"(?<![\w/.-])maya/(?=(?:{SUBS})/|\w+\.(?:h|hpp|cuh|inc)\b)"), "saguaro/"),
         (re.compile(rf"(?<![\w/.-])strata/(?=(?:{SUBS})/|\w+\.(?:h|hpp|cuh|inc)\b)"), "saguaro_qfn/"),
         (re.compile(r'("include" */ *)"maya"'), r'\1"saguaro"'),
         (re.compile(r'("include" */ *)"strata"'), r'\1"saguaro_qfn"'),
         (re.compile(r'"strata/(?=%s|\{)'), '"saguaro_qfn/'), (re.compile(r'"maya/(?=%s|\{)'), '"saguaro/'))
# history, notices, and the files that must name the old folders
SKIP = re.compile(r"^(CHANGELOG\.md|NOTICE.*|LICENSE.*|third_party/.*|docs/research/.*|docs/history/.*|docs/DIVERGENCE\.md|"
                  r"docs/dev/.*(TRIAGE|INTAKE|HISTORY).*|tools/saguaro/rename_.*|tools/test_rename_.*|tools/test_update_.*)$")
KEEP_LINE = re.compile(r"untracked|leftover", re.I)      # the update's stale top-level include/strata: its real name


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True, text=True).stdout


def rewrite(text):
    out = []
    for line in text.splitlines(keepends=True):
        if not KEEP_LINE.search(line):
            for rx, new in RULES:
                line = rx.sub(new, line)
        out.append(line)
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    check = ap.parse_args().check
    left = [old for old, _ in MOVES if git("ls-files", old).strip()]
    if not check:
        for old, new in MOVES:
            for f in git("ls-files", "-z", old).split("\0"):
                if f:
                    to = ROOT / (new + f[len(old):])
                    to.parent.mkdir(parents=True, exist_ok=True)
                    git("mv", f, str(to.relative_to(ROOT)))
    names = []
    for f in git("ls-files", "-z").split("\0"):
        p = ROOT / f
        if not f or SKIP.match(f) or p.is_symlink() or not p.is_file():
            continue
        try:
            text = p.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        new = rewrite(text)
        if new != text:
            names.append(f)
            if not check:
                p.write_bytes(new.encode("utf-8"))
    if check:
        for f in left + names:
            print("old header folder:", f)
        return 1 if left or names else 0
    print(f"rename_folders: {len(names)} files rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
