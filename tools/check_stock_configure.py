"""tools/check_stock_configure.py - a CPU-only check that configures the build exactly the way the stock setup
does - one shared folder, every engine in it - and dry-runs ninja over the result.

Why: v1.4.0-beta.2 shipped with a build ninja refused ("third_party/ggml-tq/tq.cuh is defined as an output
multiple times") only in the folder that configures BOTH the DS4/GLM targets and Qwen4's engine
(SAGUARO_QFN=ON) - the stock setup's shared build/; every build that configured one engine alone passed (the
trellis overlay listed tq.cuh as a configure input twice - configure_file already adds it - and ninja refuses
the duplicate; fixed in 71c3973032).  An integration build that configured one engine could not catch it, so
this check configures the stock way and refuses the tree when the shared folder breaks.

    python tools/check_stock_configure.py [repo] [--llama-dir DIR]   # exit 1 on a configure or ninja error

The option list is not kept here: it is read from saguaro.py's own builder functions - compile_engine (CUDA)
and compile_engine_hip (HIP) run with cmake_steps patched to capture the configure line they pass and to stop
there (no stamp, no build/ write, no compile) - for an install that has every engine (target QFN_TARGET: the
top project's options plus -DSAGUARO_QFN=ON and -DSAGUARO_QFN_GGML_DIR).  The check then runs that very line
into a fresh folder under scratch/check-stock-configure/<variant>/ (only -B repointed) and `ninja -n`: first
the default target, then every target the manifest declares (`ninja -t targets all`), so an edge ninja cannot
plan fails here even out of the default target (engines/qfn's are).  A configure error or any ninja error is
a FAIL.

Backends: CUDA for sm_75 (the T4 generation) and sm_61 (the P40 generation), each with the newest toolkit that
can build that arch (the setup's own nvcc_range filter, then toolchain_for's probe for the C++ compiler the
pair takes); HIP - configure needs no GPU - on the box's ROCm with the setup's HIP arch list.  A backend whose
compiler is missing is skipped and said so: a box with no CUDA 12.x toolkit or no ROCm is not a tree failure.
With no llama.cpp checkout (--llama-dir, $SAGUARO_LLAMA_DIR, then <repo>/third_party/llama.cpp) the whole
check SKIPs: the stock options name it, and the trellis overlay - the 1.4.0-beta.2 break's own ground - only
runs against one.

CPU only: cmake configures (it compiles its compiler-check programs and runs none of them), ninja dry-runs
(-n plans, executes nothing), no GPU is touched and no engine is built.  Windows: SKIP - the setup builds
there inside Visual Studio's environment; this check configures directly.  Exit code 0 clean or SKIP, 1 a
FAIL.  The build folders and the logs stay under scratch/check-stock-configure/ for reading."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

CUDA_ARCHS = (75, 61)             # (the plan's two: sm_75 and sm_61 toolchain where present - T4 and P40)
TIMEOUT = 3600                    # (one configure on a cold box: compiler checks + the trellis overlay)
CHUNK = 1000                      # (targets per `ninja -n` invocation: argv has its limit)
SRC = "check-stock-configure"     # (the builder's src argument for the capture: no engine is built)


def find_repo(argv_repo: str | None) -> Path:
    return Path(argv_repo).resolve() if argv_repo else Path(__file__).resolve().parents[1]


def load_saguaro(repo: Path):
    """The tree's own saguaro.py, imported in-process: the options come from its builder functions, so the
    check and the setup cannot drift (the plan's rule: read them from the builder, do not copy a list by
    hand).  The tree's root and tools/ go to the front of sys.path, so saguaro's own imports (setup,
    config_names, ...) resolve in THIS tree.  One tree per process: a module already imported under another
    tree's path stays cached under its name."""
    import importlib.util
    repo = repo.resolve()
    for p in (str(repo / "tools"), str(repo)):
        while p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)
    path = repo / "saguaro.py"
    if not path.exists():
        raise SystemExit(f"check_stock_configure: {path} is not there - not a saguaro tree")
    spec = importlib.util.spec_from_file_location("_saguaro_under_check", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Captured(Exception):
    """The patched cmake_steps raises it: the builder stops at the configure line, and nothing that follows
    it - the stamp write, build/, the compile - runs."""


def stock_options(mod, kind: str, archs=None, nvcc=None, pc=None, llama: Path | None = None):
    """The cmake configure line the tree's own builder passes for an install that has every engine:
    compile_engine / compile_engine_hip run with cmake_steps patched to capture the conf list (and the env
    it would build in) and stop.  Returns (conf, env): conf[0] is the cmake the builder picked, and the -B
    entry is the tree's build/ - repoint_build_dir moves it to the check's own folder."""
    got = []

    def capture(conf, build, env, *a, **k):
        got.append((list(conf), dict(env)))
        raise _Captured()

    orig = mod.cmake_steps
    mod.cmake_steps = capture
    try:
        if kind == "cuda":
            mod.compile_engine(archs, [0], nvcc, None, llama, SRC, target=mod.QFN_TARGET)
        elif kind == "hip":
            mod.compile_engine_hip(pc, llama, SRC, target=mod.QFN_TARGET)
        else:
            raise ValueError(f"unknown backend {kind!r}")
    except _Captured:
        pass
    finally:
        mod.cmake_steps = orig
    if not got:
        raise RuntimeError(f"the {kind} builder never reached its build step - the options were not captured")
    return got[0]


def cuda_nvcc(mod, arch: int):
    """((nvcc, host compiler), None) for sm_<arch>, or (None, why) when the box cannot build it: the setup's
    own filter first - nvcc_range(archs) (CUDA 13 dropped Pascal and Volta, so sm_61 needs a 12.x toolkit) -
    the newest fitting toolkit, then toolchain_for's probe for the C++ compiler that pair takes (the setup's
    own picker: a toolkit whose matrix stops below the box's default g++ takes an installed g++-N)."""
    candidates = list(dict.fromkeys(c for c in mod.nvcc_candidates() if c and Path(c).exists()))
    if not candidates:
        return None, "no CUDA toolkit (nvcc) on this box"
    lo, hi = mod.nvcc_range([arch])
    fit = []
    for c in candidates:
        v = mod.S.nvcc_version(c)
        if v and v >= lo and (hi is None or v < hi):
            fit.append((c, v))
    if not fit:
        return None, (f"no installed toolkit builds sm_{arch} (the setup's filter: "
                      f"{lo[0]}.{lo[1]} <= version" + (f" < {hi[0]}.{hi[1]}" if hi else "") + ")")
    nvcc, hc = mod.toolchain_for([arch], max(fit, key=lambda cv: cv[1])[0], None)
    if not nvcc:
        return None, f"no CUDA toolkit and C++ compiler pair compiled a test file for sm_{arch} (the setup's probe)"
    return (nvcc, hc), None


def hip_pc(mod):
    """The setup's HIP machine record without the GPU probe (a configure needs no GPU): the ROCm root by the
    setup's own search ($ROCM_PATH, /opt/rocm, the newest /opt/rocm-*, a distribution's /usr), its clang++ by
    hip_clang, the setup's HIP arch list (HIP_ARCHS).  None when the box has no HIP compiler - the backend is
    skipped and said so."""
    env_root = os.environ.get("ROCM_PATH")
    root = Path(env_root or "/opt/rocm")
    if not env_root and not root.exists():
        versions = sorted(Path("/opt").glob("rocm-[0-9]*"),
                          key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)])
        if versions:
            root = versions[-1]
        elif Path("/usr/bin/hipcc").exists() and mod.hip_clang(Path("/usr")) is not None:
            root = Path("/usr")
    if not root.exists():
        return None
    root = root.resolve()
    clang = mod.hip_clang(root)
    if clang is None or clang.parent == root / "bin":
        return None
    return {"backend": "hip", "gpus": [{"index": 0, "arch": mod.HIP_ARCHS[0]}],
            "archs": list(mod.HIP_ARCHS), "rocm": str(root)}


def llama_dir(repo: Path, arg: str | None) -> Path | None:
    """The llama.cpp checkout the stock options name (MAYA_GGML_DIR and SAGUARO_QFN_GGML_DIR - one checkout
    serves both): --llama-dir, then $SAGUARO_LLAMA_DIR, then the tree's third_party/llama.cpp - a checkout
    when its ggml/ and gguf-py/ folders are there, as the setup's own test.  None when there is none: the
    check SKIPs (the trellis overlay only runs against one)."""
    for cand in (arg, os.environ.get("SAGUARO_LLAMA_DIR"), str(repo / "third_party" / "llama.cpp")):
        if cand and (Path(cand) / "ggml" / "CMakeLists.txt").exists() and (Path(cand) / "gguf-py").is_dir():
            return Path(cand).resolve()
    return None


def repoint_build_dir(conf: list, bdir: Path) -> list:
    """The captured line with its -B (the tree's build/ - the setup's shared folder) moved to the check's own
    fresh folder: every other option the builder passed stays as it is."""
    out = list(conf)
    for i, tok in enumerate(out):
        if tok == "-B" and i + 1 < len(out):
            out[i + 1] = str(bdir)
            return out
    raise RuntimeError("the captured configure line has no -B")


def tail(text: str, n: int = 40) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines[-n:])


def _ninja_from(conf: list) -> str | None:
    for tok in conf:
        if tok.startswith("-DCMAKE_MAKE_PROGRAM="):
            return tok.split("=", 1)[1]
    return None


def _run(cmd, env, log: Path) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=TIMEOUT)
    with log.open("a", encoding="utf-8", errors="replace") as f:
        f.write(" ".join(str(x) for x in cmd) + "\n" + p.stdout + p.stderr + ("\n" if p.returncode == 0 else ""))
    return p


def run_variant(name: str, conf: list, env: dict, out_root: Path) -> tuple:
    """(status, detail) for one variant: the stock configure line (with -B repointed) into a fresh folder
    under scratch/check-stock-configure/<name>, then `ninja -n` - first the default target, then every target
    the manifest declares.  A configure error or any ninja error is a fail, with the failing log's last lines;
    the folder and the logs stay for reading."""
    folder = out_root / name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    bdir = folder / "build"
    log = folder / "steps.log"
    try:
        p = _run(repoint_build_dir(conf, bdir), env, log)
    except subprocess.TimeoutExpired:
        return "fail", f"cmake configure timed out after {TIMEOUT} s"
    if p.returncode != 0:
        return "fail", (f"cmake configure failed - the log's last lines (full: {log}):\n"
                        + tail(p.stdout + p.stderr))
    ninja = _ninja_from(conf)
    if not ninja or not Path(ninja).exists():
        ninja = shutil.which("ninja")
    if not ninja:
        return "fail", "no ninja to dry-run with (the builder's -DCMAKE_MAKE_PROGRAM and PATH's both missing)"
    try:
        p = _run([ninja, "-C", str(bdir), "-n"], env, log)
    except subprocess.TimeoutExpired:
        return "fail", f"ninja -n timed out after {TIMEOUT} s"
    if p.returncode != 0:
        return "fail", (f"ninja -n failed on the default target - the log's last lines (full: {log}):\n"
                        + tail(p.stdout + p.stderr))
    try:
        p = _run([ninja, "-C", str(bdir), "-t", "targets", "all"], env, log)
    except subprocess.TimeoutExpired:
        return "fail", f"ninja -t targets all timed out after {TIMEOUT} s"
    if p.returncode != 0:
        return "fail", f"ninja -t targets all failed - the manifest will not load (full: {log})"
    names = []
    for line in p.stdout.splitlines():
        t = line.split(":", 1)[0].strip()
        if t and t not in names:
            names.append(t)
    if not names:
        return "fail", "ninja -t targets all declared no target"
    for i in range(0, len(names), CHUNK):
        try:
            p = _run([ninja, "-C", str(bdir), "-n", *names[i:i + CHUNK]], env, log)
        except subprocess.TimeoutExpired:
            return "fail", f"ninja -n over all targets timed out after {TIMEOUT} s"
        if p.returncode != 0:
            return "fail", (f"ninja -n failed over all {len(names)} target(s) - the log's last lines "
                            f"(full: {log}):\n" + tail(p.stdout + p.stderr))
    return "ok", f"configure ok, {len(names)} target(s) dry-run"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", nargs="?", help="the repository to check (default: this script's parent tree)")
    ap.add_argument("--llama-dir", default=None,
                    help="a llama.cpp checkout at the pinned commit (default: $SAGUARO_LLAMA_DIR, then "
                         "<repo>/third_party/llama.cpp)")
    a = ap.parse_args(argv)
    repo = find_repo(a.repo)
    try:
        mod = load_saguaro(repo)
    except SystemExit:
        raise
    except Exception as e:                                          # noqa: BLE001 - an unimportable tree is the check's FAIL
        print(f"check_stock_configure: FAIL - the tree's saguaro.py could not be imported: {e}")
        return 1
    if mod.WIN:
        print("check_stock_configure: SKIP - Windows: the setup builds there inside Visual Studio's "
              "environment (vcvars64); this check configures directly")
        return 0
    os.environ.setdefault("TMPDIR", str(repo / "scratch" / "tmp"))
    Path(os.environ["TMPDIR"]).mkdir(parents=True, exist_ok=True)
    llama = llama_dir(repo, a.llama_dir)
    if llama is None:
        print("check_stock_configure: SKIP - no llama.cpp checkout (--llama-dir, $SAGUARO_LLAMA_DIR, or "
              f"{repo / 'third_party' / 'llama.cpp'} with its ggml/ and gguf-py/ folders): the stock options "
              "name it, and the trellis overlay - the 1.4.0-beta.2 break's ground - only runs against one")
        return 0
    out_root = repo / "scratch" / "check-stock-configure"
    out_root.mkdir(parents=True, exist_ok=True)
    results = []

    def report(name, status, detail):
        results.append((name, status, detail))
        print(f"check_stock_configure: {status.upper()} {name}" + (f" - {detail}" if detail else ""))

    for arch in CUDA_ARCHS:
        name = f"cuda-sm{arch}"
        pick, why = cuda_nvcc(mod, arch)
        if pick is None:
            report(name, "skip", why)
            continue
        print(f"--- {name}: the stock setup's configure + ninja -n ({pick[0]}) ---", flush=True)
        try:
            conf, env = stock_options(mod, "cuda", archs=[arch], nvcc=pick[0], llama=llama)
        except SystemExit:
            report(name, "skip", "the setup's builder stopped before its configure line - its reason is above")
            continue
        report(name, *run_variant(name, conf, env, out_root))
    pc = hip_pc(mod)
    if pc is None:
        report("hip", "skip", "no HIP compiler on this box (no ROCm root with its clang++: $ROCM_PATH, "
                              "/opt/rocm, /opt/rocm-*, or a distribution's /usr) - configure needs no GPU, "
                              "but none is installed")
    else:
        print(f"--- hip: the stock setup's configure + ninja -n (ROCm {pc['rocm']}, "
              f"{', '.join(pc['archs'])}) ---", flush=True)
        try:
            conf, env = stock_options(mod, "hip", pc=pc, llama=llama)
        except SystemExit:
            report("hip", "skip", "the setup's builder stopped before its configure line - its reason is above")
        else:
            report("hip", *run_variant("hip", conf, env, out_root))
    failed = [r for r in results if r[1] == "fail"]
    skipped = [r for r in results if r[1] == "skip"]
    ran = len(results) - len(skipped)
    print(f"check_stock_configure: {ran} of {len(results)} variant(s) configured with the stock setup's own "
          f"options (every engine in one folder) and dry-run"
          + (f", {len(skipped)} skipped" if skipped else "")
          + (f", {len(failed)} FAILED" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())