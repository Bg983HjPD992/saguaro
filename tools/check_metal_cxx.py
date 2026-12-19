"""tools/check_metal_cxx.py - the Mac build must COMPILE: engines/qfn/metal's CMake configured on this box with a
stub toolchain, then every plain C++ source of the strata_metal_host and mtl_rt targets run through the compiler's
-fsyntax-only with the exact flags CMake generated for the Mac build.

Twice a Metal-only build break reached a Mac gate: 1.3.9-rc2's link break (check_non_linux's phase 2 catches that
one) and 1.4.0-beta.6's - p8-one-sampler moved the sampler chain to runtime/sample and engines/qfn/include/
strata/kernels/sampler.hpp grew `#include "saguaro/sample/chain.hpp"`, while engines/qfn/metal/CMakeLists.txt's
strata_metal_host - unlike the CUDA / HIP build's, which has carried runtime/sample/include since p8-one-sampler -
had no such include directory: the Mac's compile of verify.cpp / mtp.cpp / mtp_pass.cpp / prefill.cpp died on
`saguaro/sample/chain.hpp: No such file or directory`, found only on the Mac (9ec794c47, q1-mac-b6-build).  Linux
cannot compile Objective-C++ or Metal, but it can do the two halves that catch this class:

  Phase 1 - the configure.  engines/qfn/metal is configured on this box with a stub toolchain written into the
  run's work folder: CMAKE_SYSTEM_NAME=Darwin (so the project's `if(NOT APPLE)` guard passes and APPLE is what a
  Mac's CMake sets), this box's own C / C++ compilers, the compiler checks skipped (CMAKE_<LANG>_COMPILER_WORKS;
  OBJCXX's ABI probe still runs and fails here - non-fatally on CMake 3.31, and a CMake that makes it fatal
  turns into a named configure FAIL).  The Metal-only language is left unbuilt: the one .mm source is never
  compiled (it is on the skip list below).  METAL_CPP_DIR points at a stub
  Metal/Metal.hpp (the CMakeLists only tests the directory's existence; nothing metal-cpp is compiled) and
  SAGUARO_GGML_DIR at a stub ggml/ (its CMakeLists defines the ggml-base and ggml-cpu target names the Metal
  CMakeLists links against; nothing of ggml is built - the real ggml headers, when a llama.cpp checkout is found,
  go on the include path in phase 2 instead, the three -I paths the CMakeLists would have taken from
  SAGUARO_GGML_DIR).  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON makes the build files the phase-2 flags' source: every
  entry's flags ARE the Mac build's own - the metal_compat stubs first, the SAGUARO_GPU_METAL /
  SAGUARO_NATIVE_EXPERTS / STRATA_VERSION defines, -O2, the target's include directories.  A configure that
  fails is a FAIL: the Mac build's CMake project is broken on every platform, this box included.

  Phase 2 - the syntax pass.  Every compile entry of the two targets (the CMakeFiles/strata_metal_host.dir and
  CMakeFiles/mtl_rt.dir object folders) is run through the compiler with its own flags plus -fsyntax-only -
  the same cheap pass check_non_linux uses - under two adjustments this box needs and a Mac never sees:
  -Ulinux -Uunix (this box's gcc predefines `linux 1` and `unix 1` in the gnu++ dialect the Metal CMakeLists
  selects - CMAKE_CXX_STANDARD 20 with extensions on; Mac's clang defines neither in any dialect, and without
  the undefs runtime/mem's binding.hpp `enum class BindingOs { linux, ... }` breaks HERE and nowhere else) and
  the real ggml checkout's three include paths when one is found (--ggml-dir, $SAGUARO_GGML_DIR,
  third_party/llama.cpp - the check_non_linux precedence), so the ggml.h sources compile against the real
  header instead of skipping.  A source that does not compile is a FAIL naming the compiler's first lines -
  except the two classes that are this box's limit and are named, never hidden (the qfn-metal CI job in
  .github/workflows/macos.yml compiles both with the real SDK and the real ggml):

    * the Apple-only files on the explicit skip list below (reason with each), and a source that turns out to
      include an Apple header (Foundation/..., Metal/..., mach/..., ...) and is NOT on the list: a FAIL naming
      the header - the list is added to deliberately, with its reason, never grown silently;
    * a source that includes ggml.h with no llama.cpp checkout found: a named SKIP.

  The set is the build's own, not this file's: the sources are the two targets' compile entries as CMake wrote
  them, so a source added to SAGUARO_METAL_HOST_SOURCES or to the mtl_rt library is checked without touching
  this file - and a target renamed away, or one that produced no entries, is a FAIL naming it (the source list
  moved; update this check).  The strata executable's sources (generate.cpp and its peers) and the engine
  library (strata_metal_kernels: the MSL-adjacent window.cpp / stream.cpp, the metal-cpp device runtime) are
  NOT in this check's set - the plan (PLAN-ci-metal-configure) scopes it to strata_metal_host + mtl_rt, the
  shared host sources and the kernel tree's plain C++ - and the Apple-only half of those targets stays with the
  qfn-metal CI job.

No CMake or no C++ compiler on the box: the check SKIPs (exit 0) - the gate runs this as a pre-check and must
not refuse a host over a missing toolchain (check_non_linux's own rule).  CPU only: nothing is run, nothing
touches a GPU.

    python tools/check_metal_cxx.py [repo] [--ggml-dir DIR]
        # exit 1 on a configure failure or a source that does not compile

Every run takes its own work folder - a fresh tempfile.mkdtemp under the tree's scratch/ (the gate-parallel-
scratch rule check_non_linux follows: two gates started at once never share a file), holding the toolchain, the
stubs and the build, removed when the run ends.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# The Apple-only files of the two targets' source sets, with the reason each is not compiled here.  The plan's
# rule: explicit, with reasons - a source that fails on an Apple header and is not on it is a FAIL, so the list
# only grows by a deliberate edit that names why.
APPLE_ONLY = {
    "engines/qfn/metal/src/mtl_rt.mm":
        "Objective-C++ - the Metal runtime face (mtl_rt's .mm source): this box has no Objective-C++ compiler "
        "and no Metal SDK, so the language is skipped at the configure and the source is never compiled; the "
        "qfn-metal CI job (macos.yml) compiles it with the real SDK",
}

# A header only Apple's SDK provides, by its include-path shape: a source that includes one and is not on
# APPLE_ONLY fails here with the header named (the list is the deliberate remedy).
APPLE_HEADER = re.compile(
    r"^(?:Foundation|Metal|MetalKit|MetalPerformanceShaders|AppKit|Cocoa|CoreFoundation|CoreVideo|"
    r"CoreGraphics|CoreMedia|CoreImage|CoreAudio|AudioToolbox|AVFoundation|QuartzCore|IOKit|Security|System|"
    r"CommonCrypto|objc|ObjectiveC|os|mach|libkern|dispatch|xpc|UIKit|GameController|Accelerate|vImage)/")
# the compiler's missing-header line, gcc's and clang's wordings: "fatal error: X: No such file or directory"
# and "fatal error: 'X' file not found"
MISSING_HEADER = re.compile(r"fatal error: '?\"?([^'\":\n]+)'?\"?: (?:No such file or directory|file not found)")
HOST_TARGET_DIR = "CMakeFiles/strata_metal_host.dir"
RT_TARGET_DIR = "CMakeFiles/mtl_rt.dir"
GGML_INCLUDES = ("ggml/include", "ggml/src", "ggml/src/ggml-cpu")


def find_repo(argv_repo: str | None) -> Path:
    return Path(argv_repo).resolve() if argv_repo else Path(__file__).resolve().parents[1]


def new_work(repo: Path) -> Path:
    """This run's own work folder: a fresh tempfile.mkdtemp under the tree's scratch/ (the caller removes it)."""
    scratch = repo / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="check-metal-cxx-", dir=scratch))


def c_compiler() -> str | None:
    for c in ("cc", "gcc", "clang"):
        path = shutil.which(c)
        if path:
            return path
    return None


def cxx_compiler() -> str | None:
    for c in ("c++", "g++", "clang++"):
        path = shutil.which(c)
        if path:
            return path
    return None


def ggml_checkout(repo: Path, arg: str | None) -> Path | None:
    """A llama.cpp checkout for the real ggml headers (the check_non_linux precedence): --ggml-dir, then
    $SAGUARO_GGML_DIR, then third_party/llama.cpp where the CI workflows and the setup check it out."""
    for cand in (arg, os.environ.get("SAGUARO_GGML_DIR"), str(repo / "third_party/llama.cpp")):
        if cand and (Path(cand) / "ggml" / "CMakeLists.txt").exists():
            return Path(cand)
    return None


def write_stubs(work: Path) -> tuple:
    """The configure's two stubs, in the run's work folder: metal-cpp's Metal/Metal.hpp (the CMakeLists only
    tests METAL_CPP_DIR's existence - nothing metal-cpp is ever compiled here) and a ggml/ whose CMakeLists
    defines the two target names the Metal CMakeLists links against (nothing is built; the real checkout's
    headers, when one is found, ride phase 2's include path instead).  Returns (metal_cpp_dir, ggml_dir)."""
    metal_cpp = work / "metal-cpp-stub"
    (metal_cpp / "Metal").mkdir(parents=True)
    (metal_cpp / "Metal" / "Metal.hpp").write_text(
        "// stub: the check's configure-only placeholder - the real metal-cpp header is Apple's, and nothing\n"
        "// here is ever compiled (the metal-cpp / Objective-C++ sources are on the check's skip list)\n",
        encoding="utf-8")
    ggml = work / "ggml-stub"
    (ggml / "ggml").mkdir(parents=True)
    (ggml / "ggml" / "CMakeLists.txt").write_text(
        "# stub: the check's configure-only placeholder for a llama.cpp checkout's ggml/ subdir - the real\n"
        "# add_subdirectory needs ggml/CMakeLists.txt to exist, and only the two target names the Metal\n"
        "# CMakeLists links against have to be defined; nothing is built\n"
        "add_library(ggml-base INTERFACE)\nadd_library(ggml-cpu INTERFACE)\n",
        encoding="utf-8")
    return metal_cpp, ggml


def write_toolchain(work: Path, cc: str, cxx: str) -> Path:
    """The stub toolchain: CMAKE_SYSTEM_NAME=Darwin so APPLE is set (the project's `if(NOT APPLE)` guard) and a
    Mac's CMake would set it, this box's compilers, the compiler checks skipped (CMAKE_<LANG>_COMPILER_WORKS -
    the checks would compile and link for a target this box is not; OBJCXX's ABI probe still runs and fails
    here, non-fatally).  Returns the toolchain file's path."""
    tc = work / "toolchain.cmake"
    tc.write_text(
        "# stub toolchain: configure engines/qfn/metal on a non-Apple box (PLAN-ci-metal-configure)\n"
        "set(CMAKE_SYSTEM_NAME Darwin)\n"
        f"set(CMAKE_C_COMPILER {cc})\n"
        f"set(CMAKE_CXX_COMPILER {cxx})\n"
        f"set(CMAKE_OBJCXX_COMPILER {cxx})\n"
        "set(CMAKE_C_COMPILER_WORKS 1)\n"
        "set(CMAKE_CXX_COMPILER_WORKS 1)\n"
        "set(CMAKE_OBJCXX_COMPILER_WORKS 1)\n",
        encoding="utf-8")
    return tc


def configure(repo: Path, work: Path, cc: str, cxx: str, cmake: str) -> tuple:
    """Phase 1: configure engines/qfn/metal with the stub toolchain and the two stubs, compile commands on.
    Returns (rc, output): rc 0 configured, 1 failed (output carries CMake's own words).  Ninja when the box has
    it, the default generator otherwise - the compile database is the same file either way."""
    metal_cpp, ggml = write_stubs(work)
    tc = write_toolchain(work, cc, cxx)
    cmd = [cmake, "-S", str(repo / "engines" / "qfn" / "metal"), "-B", str(work / "build")]
    if shutil.which("ninja"):
        cmd += ["-G", "Ninja"]
    cmd += [f"-DCMAKE_TOOLCHAIN_FILE={tc}", f"-DMETAL_CPP_DIR={metal_cpp}", f"-DSAGUARO_GGML_DIR={ggml}",
            "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON"]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(repo))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def target_entries(cc_json: Path) -> tuple:
    """(by_target, missing): the compile entries of the two targets - keyed by the object path's target folder,
    the build's own record of what each target compiles - and the names of the targets that produced none
    (renamed away, or the project stopped defining them: a FAIL, never a silent empty pass)."""
    data = json.loads(cc_json.read_text(encoding="utf-8"))
    by_target = {HOST_TARGET_DIR: [], RT_TARGET_DIR: []}
    for e in data:
        obj = e.get("output") or ""
        if not obj:
            m = re.search(r"-o\s+(\S+)", e.get("command") or "")
            obj = m.group(1) if m else ""
        for key in by_target:
            if key in obj:
                by_target[key].append(e)
                break
    missing = [name for key, name in ((HOST_TARGET_DIR, "strata_metal_host"), (RT_TARGET_DIR, "mtl_rt"))
               if not by_target[key]]
    return by_target, missing


def syntax_one(args) -> tuple:
    """(path, status, detail): status ok / skip / fail as check_non_linux's; the entry's own flags plus
    -Ulinux -Uunix (this box's gcc gnu++ predefines; a Mac's clang never does) plus -fsyntax-only, and the real
    ggml checkout's include paths when one was found.  A failure of the check's own machinery is that source's
    fail, never the run's."""
    try:
        return _syntax_one(args)
    except Exception as e:  # noqa: BLE001 - a vanished build folder is that source's verdict
        return args[0], "fail", f"the check itself failed: {e}"


def _syntax_one(args) -> tuple:
    entry, repo, extra_includes = args
    path = Path(entry["file"])
    rel = path.relative_to(repo).as_posix() if path.is_relative_to(repo) else str(path)
    if path.suffix == ".mm":
        reason = APPLE_ONLY.get(rel)
        if reason:
            return path, "skip", reason
        return path, "fail", (f"{rel} is Objective-C++ and not on the check's skip list - add it to APPLE_ONLY "
                              f"in tools/check_metal_cxx.py with the reason (a Mac-only source)")
    cmd = shlex.split(entry.get("command") or " ".join(entry.get("arguments", [])))
    cmd += ["-Ulinux", "-Uunix", "-fsyntax-only", *extra_includes]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=entry.get("directory") or str(repo))
    if p.returncode == 0:
        return path, "ok", ""
    out = (p.stdout or "") + (p.stderr or "")
    first = "\n  ".join([ln for ln in out.splitlines() if ln.strip()][:6])
    m = MISSING_HEADER.search(out)
    if m:
        header = m.group(1).strip()
        if header == "ggml.h" and not extra_includes:
            return path, "skip", ("includes ggml.h and no llama.cpp checkout was found (--ggml-dir, "
                                  "$SAGUARO_GGML_DIR, third_party/llama.cpp); the qfn-metal CI job compiles it "
                                  "with the real ggml")
        if APPLE_HEADER.match(header):
            reason = APPLE_ONLY.get(rel)
            if reason:
                return path, "skip", reason
            return path, "fail", (f"includes {header}, an Apple header, and the file is not on the check's skip "
                                  f"list - add it to APPLE_ONLY in tools/check_metal_cxx.py with the reason, or "
                                  f"guard the include:\n  {first}")
        return path, "fail", (f"the Mac build's include path for this source does not provide {header} - the "
                              f"beta.6 class: a shared header gained a dependency whose include directory "
                              f"engines/qfn/metal/CMakeLists.txt does not give strata_metal_host:\n  {first}")
    return path, "fail", f"the Mac build's flags do not compile it:\n  {first}"


def metal_cxx_phase(repo: Path, cc: str, cxx: str, cmake: str, ggml_arg: str | None,
                    work: Path | None = None) -> int:
    """The whole check (the module docstring): configure, then the syntax pass.  Returns the exit code - 0 clean
    (or a SKIP), 1 a configure failure or a source that does not compile."""
    ggml = ggml_checkout(repo, ggml_arg)
    own = work is None
    if own:
        work = new_work(repo)
    rc = 0
    try:
        print("--- configure: engines/qfn/metal with the stub toolchain (APPLE faked, the Metal-only languages "
              "skipped) ---", flush=True)
        cfg_rc, out = configure(repo, work, cc, cxx, cmake)
        if cfg_rc != 0:
            print(out, end="" if out.endswith("\n") else "\n")
            print("FAIL configure: engines/qfn/metal does not configure under the stub toolchain - the Mac "
                  "build's CMake project is broken on every platform, this box included")
            return 1
        cc_json = work / "build" / "compile_commands.json"
        if not cc_json.exists():
            print("FAIL configure: it ran but wrote no compile_commands.json - the check has no flags to "
                  "compile with; the project stopped exporting them")
            return 1
        by_target, missing = target_entries(cc_json)
        if missing:
            for name in missing:
                print(f"FAIL {name}: the configure produced no compile entries for it - the target moved or the "
                      f"project stopped defining it; update tools/check_metal_cxx.py")
            return 1
        extra_includes: list = []
        if ggml is not None:
            extra_includes = [f"-I{ggml / rel}" for rel in GGML_INCLUDES]
            ggml_note = f"ggml headers: {ggml} (the real checkout)"
        else:
            ggml_note = "no llama.cpp checkout: the ggml.h sources skip by name"
        entries = by_target[HOST_TARGET_DIR] + by_target[RT_TARGET_DIR]
        print(f"--- syntax pass: {len(entries)} source(s) (strata_metal_host {len(by_target[HOST_TARGET_DIR])}, "
              f"mtl_rt {len(by_target[RT_TARGET_DIR])}), -fsyntax-only with the flags CMake generated for the Mac "
              f"build ({ggml_note}) ---", flush=True)
        results = []
        jobs = [(e, repo, extra_includes) for e in entries]
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) // 2)) as ex:
            for r in ex.map(syntax_one, jobs):
                results.append(r)
                path, status, detail = r
                if status != "ok":
                    print(f"{status.upper()} {path.relative_to(repo) if path.is_relative_to(repo) else path}"
                          + (f": {detail}" if detail else ""))
        failed = [r for r in results if r[1] == "fail"]
        skipped = [r for r in results if r[1] == "skip"]
        print(f"check_metal_cxx: {len(results) - len(skipped) - len(failed)} of {len(results)} source(s) checked "
              f"(strata_metal_host + mtl_rt, -fsyntax-only under the Mac build's own flags)"
              + (f", {len(skipped)} skipped" if skipped else "")
              + (f", {len(failed)} FAILED" if failed else ""))
        rc = 1 if failed else 0
    finally:
        if own:
            shutil.rmtree(work, ignore_errors=True)
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", nargs="?", help="the repository (default: this script's parent tree)")
    ap.add_argument("--ggml-dir", default=None, help="a llama.cpp checkout for the real ggml headers "
                                                     "(default: $SAGUARO_GGML_DIR, then third_party/llama.cpp)")
    a = ap.parse_args(argv)
    repo = find_repo(a.repo)
    cc, cxx, cmake = c_compiler(), cxx_compiler(), shutil.which("cmake")
    if cmake is None or cc is None or cxx is None:
        print("check_metal_cxx: SKIP - no CMake / no C++ compiler (c++ / g++ / clang++) on this box (the gate "
              "runs this as a pre-check and must not refuse a host over a missing toolchain)")
        return 0
    work = new_work(repo)
    try:
        return metal_cxx_phase(repo, cc, cxx, cmake, a.ggml_dir, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())