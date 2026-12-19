"""tools/test_check_metal_cxx.py - the check must catch the 1.4.0-beta.6 class: a shared header gained a
dependency (p8-one-sampler's sampler chain at runtime/sample) whose include directory engines/qfn/metal's
CMakeLists.txt does not give strata_metal_host, and the Mac's compile of the host sources died on a missing
`saguaro/sample/chain.hpp` while every other build stayed green (9ec794c47 fixed it; the check's proof ran on
this branch with the bug live: verify.cpp / mtp.cpp / mtp_pass.cpp / prefill.cpp named, exit 1).  The fixtures
are mini repos - a CMakeLists with the project's `if(NOT APPLE)` guard (the check's stub toolchain must be what
makes APPLE true), the two targets under their real names, and sources in the shapes that matter: the beta.6
missing-header shape and its fix, a ggml.h source (skipped by name without a checkout, compiled with one), an
Apple-header source (the skip list's discipline: named reason or FAIL, never silent), an unlisted .mm, a
renamed target and a broken configure.  The real tree is pinned green.  No GPU, no Apple toolchain, nothing run
beyond the syntax passes themselves.

    python -m unittest tools.test_check_metal_cxx

Also (gate-parallel-scratch, the rule check_non_linux's TwoRunsAtOnce pins): two release gates started at once
from one tree must not share the check's work folder - every run takes a fresh tempfile.mkdtemp under the tree's
scratch/ and removes it after; TwoRunsAtOnce runs two mains at once against a mini repo with the configure
replaced by a recorder.
"""
from contextlib import redirect_stdout
import contextlib
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_metal_cxx as C  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
HAS_CMAKE = shutil.which("cmake") is not None
HAS_CXX = C.cxx_compiler() is not None and C.c_compiler() is not None
NEED_TOOLS = unittest.skipUnless(HAS_CMAKE and HAS_CXX, "no CMake / no C++ compiler (c++ / g++ / clang++) on this box")

HOST_CPP = """#include "fixture.hpp"

// the -Ulinux -Uunix pin: this box's gcc predefines `linux 1` in the gnu++ dialect the Metal CMakeLists
// selects; a Mac's clang never does, and runtime/mem's binding.hpp declares an enumerator named `linux`
// (the real tree's shape, miniaturised - without the undefs this source breaks here and nowhere else)
enum class Os { linux, windows, macos };

int host_fn(int x) { return fixture_fn(x) + (int) Os::linux; }
int fixture_fn(int x) { return x; }
"""

VERIFY_CPP = """#include "saguaro/sample/chain.hpp"

int verify_fn(int x) { return saguaro::sample::chain_fn(x); }
"""

CHAIN_HPP = """#pragma once
namespace saguaro::sample {
inline int chain_fn(int x) { return x; }
}
"""

GGML_USER_CPP = """#include "ggml.h"

int ggml_user_fn(int x) { return x; }
"""

APPLE_INC_CPP = """#include <Foundation/Foundation.h>

int apple_fn(int x) { return x; }
"""

MTL_RT_MM = "// Objective-C++ - the real mtl_rt.mm's shape: on the check's skip list\n"
REF_CPP = "int ref_fn(int x) { return x; }\n"
OTHER_MM = "// an unlisted .mm - the skip list's discipline test\n"


def fixture(root: Path, fixed: bool = False, ggml_user: bool = True, unlisted_mm: bool = False,
            apple_cpp: bool = False):
    """a mini repo in the Metal project's shape: the `if(NOT APPLE)` guard, the two targets under their real
    names, the host set from ${S} (host.cpp always, verify.cpp always - the beta.6 shape, ggml_user.cpp and
    apple_inc.cpp on demand), and mtl_rt (mtl_rt.mm + ref.cpp, other.mm on demand).  fixed=True gives
    strata_metal_host the runtime/sample/include directory the fix (9ec794c47) added."""
    qfn = root / "engines" / "qfn"
    (qfn / "metal" / "inc").mkdir(parents=True)
    (qfn / "metal" / "src").mkdir(parents=True)
    (qfn / "src" / "core").mkdir(parents=True)
    (root / "runtime" / "sample" / "include" / "saguaro" / "sample").mkdir(parents=True)
    (qfn / "metal" / "inc" / "fixture.hpp").write_text("#pragma once\nint fixture_fn(int);\n")
    (qfn / "src" / "core" / "host.cpp").write_text(HOST_CPP)
    (qfn / "src" / "core" / "verify.cpp").write_text(VERIFY_CPP)
    (root / "runtime" / "sample" / "include" / "saguaro" / "sample" / "chain.hpp").write_text(CHAIN_HPP)
    (qfn / "metal" / "src" / "mtl_rt.mm").write_text(MTL_RT_MM)
    (qfn / "metal" / "src" / "ref.cpp").write_text(REF_CPP)
    host_sources = "  ${S}/core/host.cpp\n  ${S}/core/verify.cpp\n"
    rt_sources = "src/mtl_rt.mm src/ref.cpp"
    if ggml_user:
        (qfn / "src" / "core" / "ggml_user.cpp").write_text(GGML_USER_CPP)
        host_sources += "  ${S}/core/ggml_user.cpp\n"
    if apple_cpp:
        (qfn / "src" / "core" / "apple_inc.cpp").write_text(APPLE_INC_CPP)
        host_sources += "  ${S}/core/apple_inc.cpp\n"
    if unlisted_mm:
        (qfn / "metal" / "src" / "other.mm").write_text(OTHER_MM)
        rt_sources += " src/other.mm"
    fixed_line = ("target_include_directories(strata_metal_host PUBLIC "
                  "${CMAKE_CURRENT_SOURCE_DIR}/../../../runtime/sample/include)\n") if fixed else ""
    (qfn / "metal" / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.20)\n"
        "project(strata_metal_mini LANGUAGES C CXX OBJCXX)\n"
        "if(NOT APPLE)\n"
        '  message(FATAL_ERROR "engines/qfn/metal builds on macOS only")\n'
        "endif()\n"
        "set(CMAKE_CXX_STANDARD 20)\n"
        "set(CMAKE_CXX_STANDARD_REQUIRED ON)\n"
        "set(S ${CMAKE_CURRENT_SOURCE_DIR}/../src)\n"
        "set(SAGUARO_METAL_HOST_SOURCES\n"
        + host_sources + ")\n"
        "add_library(strata_metal_host STATIC ${SAGUARO_METAL_HOST_SOURCES})\n"
        "target_include_directories(strata_metal_host PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/inc)\n"
        + fixed_line +
        "add_library(mtl_rt STATIC " + rt_sources + ")\n"
        "target_include_directories(mtl_rt PUBLIC src)\n")


def phase(root: Path, ggml_arg: str | None = None):
    """one whole check run against a mini repo; (rc, output)."""
    out = io.StringIO()
    with redirect_stdout(out):
        rc = C.metal_cxx_phase(root, C.c_compiler(), C.cxx_compiler(), shutil.which("cmake"), ggml_arg)
    return rc, out.getvalue()


@NEED_TOOLS
class FixtureEndToEnd(unittest.TestCase):
    def test_the_beta6_shape_fails_naming_the_header(self):
        # (the tree as found on this branch carried the bug live: this is that shape - the fix's absence)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root)
            rc, out = phase(root)
            self.assertEqual(rc, 1)
            self.assertIn("chain.hpp", out)
            self.assertIn("beta.6", out)
            self.assertIn("verify.cpp", out)
            self.assertNotIn("FAIL engines/qfn/src/core/host.cpp", out,
                             "the host source compiles - only the beta.6 shape fails")

    def test_the_fixed_shape_passes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, fixed=True)
            rc, out = phase(root)
            self.assertEqual(rc, 0, out)
            self.assertIn("2 skipped", out, "the ggml.h source and the .mm, named")

    def test_a_ggml_source_skips_by_name_without_a_checkout(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, fixed=True)
            rc, out = phase(root)
            self.assertEqual(rc, 0, out)
            self.assertIn("SKIP engines/qfn/src/core/ggml_user.cpp", out)
            self.assertIn("ggml.h", out)

    def test_a_ggml_source_compiles_with_a_checkout(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, fixed=True)
            checkout = Path(d) / "llama.cpp"
            (checkout / "ggml" / "include").mkdir(parents=True)
            (checkout / "ggml" / "include" / "ggml.h").write_text("#pragma once\n")
            (checkout / "ggml" / "CMakeLists.txt").write_text("# the checkout's own marker (the detector's test)\n")
            rc, out = phase(root, str(checkout))
            self.assertEqual(rc, 0, out)
            self.assertNotIn("ggml_user.cpp", out, "with the real header on the path the source compiles, "
                                                   "it does not skip")

    def test_an_apple_header_source_fails_unless_the_skip_list_names_it(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, fixed=True, apple_cpp=True)
            rc, out = phase(root)
            self.assertEqual(rc, 1)
            self.assertIn("apple_inc.cpp", out)
            self.assertIn("Foundation/Foundation.h", out)
            self.assertIn("APPLE_ONLY", out)
            listed = dict(C.APPLE_ONLY)
            C.APPLE_ONLY["engines/qfn/src/core/apple_inc.cpp"] = "the test's reason"
            try:
                rc, out = phase(root)
                self.assertEqual(rc, 0, out)
                self.assertIn("SKIP engines/qfn/src/core/apple_inc.cpp", out)
                self.assertIn("the test's reason", out)
            finally:
                C.APPLE_ONLY.clear()
                C.APPLE_ONLY.update(listed)

    def test_an_unlisted_objcpp_source_is_a_fail(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, fixed=True, unlisted_mm=True)
            rc, out = phase(root)
            self.assertEqual(rc, 1)
            self.assertIn("other.mm", out)
            self.assertIn("APPLE_ONLY", out)

    def test_a_renamed_target_is_a_fail(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, fixed=True)
            cmake = root / "engines" / "qfn" / "metal" / "CMakeLists.txt"
            cmake.write_text(cmake.read_text()
                             .replace("add_library(mtl_rt ", "add_library(strata_metal_kernels ")
                             .replace("target_include_directories(mtl_rt ",
                                      "target_include_directories(strata_metal_kernels "))
            rc, out = phase(root)
            self.assertEqual(rc, 1)
            self.assertIn("mtl_rt", out)
            self.assertIn("moved", out)

    def test_a_broken_configure_is_a_fail(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root)
            cmake = root / "engines" / "qfn" / "metal" / "CMakeLists.txt"
            cmake.write_text(cmake.read_text() + 'message(FATAL_ERROR "the check must name a configure failure")\n')
            rc, out = phase(root)
            self.assertEqual(rc, 1)
            self.assertIn("FAIL configure", out)
            self.assertIn("the check must name a configure failure", out)


class NoToolchainSkips(unittest.TestCase):
    def test_main_skips_without_a_compiler(self):
        with tempfile.TemporaryDirectory() as d:
            out = io.StringIO()
            real = C.cxx_compiler
            C.cxx_compiler = lambda: None
            try:
                with redirect_stdout(out):
                    rc = C.main([d])
            finally:
                C.cxx_compiler = real
            self.assertEqual(rc, 0)
            self.assertIn("SKIP", out.getvalue())


@NEED_TOOLS
class RealTree(unittest.TestCase):
    def test_the_real_tree_compiles_under_the_macs_own_flags(self):
        # (the plan's proof, as a pin: with the fix (0fdbb1fa9) the real tree is green; with the bug live as
        # found on this branch the run named verify.cpp / mtp.cpp / mtp_pass.cpp / prefill.cpp and exited 1)
        out = io.StringIO()
        with redirect_stdout(out):
            rc = C.main([])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("source(s) checked", out.getvalue())
        self.assertNotIn("FAILED", out.getvalue())


@NEED_TOOLS
class TwoRunsAtOnce(unittest.TestCase):
    def setUp(self):
        (REPO / "scratch").mkdir(exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="cmc-fixture-", dir=REPO / "scratch"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        fixture(self.tmp, fixed=True)
        self.works = []                     # (work folder, existed while the run held it) each run's configure saw
        self.errors = []
        self.barrier = threading.Barrier(2, timeout=60)
        self._patch(C, "configure", self.record_configure)

    def _patch(self, module, name, value):
        real = getattr(module, name)
        setattr(module, name, value)
        self.addCleanup(setattr, module, name, real)

    def record_configure(self, repo, work, cc, cxx, cmake):
        """the recorder in place of the configure: it notes the run's work folder while the run holds it, writes
        a compile database pointing at the fixture's self-contained ref.cpp (so the syntax pass really runs),
        waits for the other run to be here too (the two mains overlap for real), then passes."""
        build = work / "build"
        build.mkdir(parents=True, exist_ok=True)
        ref = repo / "engines" / "qfn" / "metal" / "src" / "ref.cpp"
        entries = []
        for target in ("strata_metal_host", "mtl_rt"):
            obj = f"CMakeFiles/{target}.dir/ref.cpp.o"
            entries.append({"directory": str(build), "file": str(ref),
                            "command": f"{cxx} {ref} -o {build / obj}", "output": obj})
        (build / "compile_commands.json").write_text(json.dumps(entries))
        self.works.append((work, work.is_dir()))
        try:
            self.barrier.wait()
        except threading.BrokenBarrierError as e:
            self.errors.append(str(e))
        return 0, ""

    def run_main(self):
        with contextlib.redirect_stdout(io.StringIO()):
            C.main([str(self.tmp)])

    def test_two_runs_at_once_use_different_folders(self):
        threads = [threading.Thread(target=self.run_main) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=120)
        self.assertEqual(self.errors, [], "the two runs did not overlap (the barrier broke)")
        self.assertEqual(len(self.works), 2, "each run must reach the configure once")
        first, second = (work for work, _existed in self.works)
        self.assertNotEqual(first, second, "two runs at once shared one work folder")
        for work, existed in self.works:
            self.assertTrue(existed, f"the run's work folder {work} was not there while it configured")
            self.assertTrue(work.is_relative_to(self.tmp / "scratch"),
                            f"the work folder {work} is not under the tree's scratch/")
            self.assertFalse(work.exists(), f"the run's work folder {work} was left behind")
        leftovers = [p for p in (self.tmp / "scratch").glob("check-metal-cxx-*")]
        self.assertEqual(leftovers, [], f"work folders left in the tree's scratch/: {leftovers}")


if __name__ == "__main__":
    unittest.main()