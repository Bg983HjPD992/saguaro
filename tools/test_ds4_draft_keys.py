"""tools/test_ds4_draft_keys.py - the engine's DSpark drafter keys with no drafter loaded (PLAN-ds4-1214-xs2-default
item 2): SAGUARO_DS4_DRAFT_VRAM / SAGUARO_DS4_DRAFT_DEV set with --dspark none (or a pack without a drafter) are a
one-line "ignored: no drafter" note, not a failed load - the load used to fail over them (ds4_model.cu's draft checks
returning false, "no DSpark blocks loaded (--dspark none)", exit 1 at ds4_main.cpp's load).

The two checks compile src/ds4/ds4_model.cu's real draft_caps / draft_devs against a small host fixture (the
tools/test_ds4_prompt_skip.py pattern) and pin the source's shape, so a reword or a reverted branch fails here.
CPU only: no GPU, no engine, no model.

    python -m unittest tools.test_ds4_draft_keys
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src" / "ds4" / "ds4_model.cu").read_text()


def _method(marker: str) -> str:
    """A method of src/ds4/ds4_model.cu, verbatim, up to its closing brace at the method's own indent."""
    start = SOURCE.index(marker)
    end = SOURCE.index("\n    }", start) + len("\n    }")
    return SOURCE[start:end]


class DraftKeyNotes(unittest.TestCase):
    """The engine's own draft_caps / draft_devs, compiled host-only: with no DSpark blocks the keys are ignored with
    one line (true, the vectors empty, no error); with blocks the caps and the members are placed as before, and the
    real errors - a malformed list, a count neither 1 nor the blocks', a cap past a block's experts - still fail."""

    def test_the_keys_are_ignored_without_a_drafter(self):
        compiler = shutil.which("c++") or shutil.which("g++")
        if compiler is None:
            self.skipTest("a host C++ compiler is needed")
        fixture = r'''
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include "maya/platform/saguaro_env.hpp"
using maya::platform::saguaro_env;   // (ds4_model.cu's own using, as the file has it)

struct Layer { int n_exp = 0; int n_cls = 1; int grp = 0; };
struct Group { std::vector<int> mem; };
struct Dev { int id = 0; };
struct Geo { int n_mtp = 0; int nl = 40; int d_n_exp = 128; };

struct Model {
    Geo g;
    std::vector<Layer> L;
    std::vector<Group> groups;
    std::vector<Dev> devs;
    std::vector<int> draft_vram;
    std::vector<int> draft_dev;
CAPS
DEVS
};

static int failures = 0;
static void check(bool got, bool want, const char* what) {
    if (got != want) { std::printf("FAIL: %s: got %d, want %d\n", what, (int) got, (int) want); ++failures; }
}

int main(int, char** argv) {
    if (freopen(argv[1], "w", stderr) == nullptr) { std::perror("freopen"); return 2; }
    Model m;
    m.L.assign(43, Layer{});
    for (int i = 40; i < 43; ++i) m.L[(size_t)i].n_exp = 128;
    m.groups = {Group{{0, 1, 2, 3}}};
    m.devs = {Dev{0}, Dev{1}, Dev{2}, Dev{3}};
    std::string err;
    // unset: true, nothing placed (the existing behaviour)
    unsetenv("SAGUARO_DS4_DRAFT_VRAM"); unsetenv("SAGUARO_DS4_DRAFT_DEV");
    check(m.draft_caps(err), true, "caps unset");
    check(m.draft_vram.empty(), true, "caps unset empty");
    check(m.draft_devs(err), true, "devs unset");
    check(m.draft_dev.empty(), true, "devs unset empty");
    // the fix: set with no blocks (--dspark none, or a pack without a drafter): true, nothing placed, no error -
    // the load does not fail over a key that does nothing there
    m.g.n_mtp = 0;
    setenv("SAGUARO_DS4_DRAFT_VRAM", "32", 1);
    err.clear();
    check(m.draft_caps(err), true, "caps with no blocks");
    check(m.draft_vram.empty(), true, "caps with no blocks empty");
    check(err.empty(), true, "caps with no blocks no error");
    setenv("SAGUARO_DS4_DRAFT_DEV", "3", 1);
    err.clear();
    check(m.draft_devs(err), true, "devs with no blocks");
    check(m.draft_dev.empty(), true, "devs with no blocks empty");
    check(err.empty(), true, "devs with no blocks no error");
    unsetenv("SAGUARO_DS4_DRAFT_DEV");
    // with blocks the keys place as before: one value for every block
    m.g.n_mtp = 3;
    setenv("SAGUARO_DS4_DRAFT_VRAM", "32", 1);
    err.clear();
    check(m.draft_caps(err), true, "caps 32 over three blocks");
    check(m.draft_vram.size() == 3 && m.draft_vram[0] == 32 && m.draft_vram[1] == 32 && m.draft_vram[2] == 32,
          true, "caps 32 x3");
    unsetenv("SAGUARO_DS4_DRAFT_VRAM");
    setenv("SAGUARO_DS4_DRAFT_DEV", "0", 1);
    err.clear();
    check(m.draft_devs(err), true, "devs 0 over three blocks");
    check(m.draft_dev.size() == 3 && m.draft_dev[0] == 0 && m.draft_dev[2] == 0, true, "devs 0 x3");
    // the real errors still fail the load
    setenv("SAGUARO_DS4_DRAFT_VRAM", "999", 1);
    err.clear();
    check(m.draft_caps(err), false, "a cap past the block's experts fails");
    check(!err.empty(), true, "the cap's error is worded");
    setenv("SAGUARO_DS4_DRAFT_VRAM", "x", 1);
    err.clear();
    check(m.draft_caps(err), false, "a malformed list fails");
    fclose(stderr);
    // the one-line notes, read back from where stderr went
    FILE* f = fopen(argv[1], "r");
    std::string log, line;
    char buf[512];
    while (fgets(buf, sizeof buf, f)) log += buf;
    fclose(f);
    check(log.find("DS4_DRAFT_VRAM=32 ignored: no drafter") != std::string::npos, true, "the DRAFT_VRAM note");
    check(log.find("DS4_DRAFT_DEV=3 ignored: no drafter") != std::string::npos, true, "the DRAFT_DEV note");
    if (failures == 0) std::printf("ALL OK\n");
    return failures == 0 ? 0 : 1;
}
'''.replace("CAPS", _method("    bool draft_caps(std::string& err) {")) \
            .replace("DEVS", _method("    bool draft_devs(std::string& err) {"))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            cpp = path / "draft_keys.cpp"
            exe = path / "draft_keys"
            cpp.write_text(fixture, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                                    "-I", str(ROOT / "include"), str(cpp), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=60)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            notes = path / "notes.txt"
            run = subprocess.run([str(exe), str(notes)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("ALL OK", run.stdout)


class DraftKeySourceShape(unittest.TestCase):
    """The source's shape, pinned so a reword or a reverted branch fails here even where the compile cannot run:
    both checks take the no-blocks branch before any parsing, say the one-line note, and return true; the old
    'no DSpark blocks loaded (--dspark none)' load failure is gone from both; DRAFT_GPU (not the plan's) still
    fails without blocks."""

    def test_draft_caps_ignores_without_blocks(self):
        body = _method("    bool draft_caps(std::string& err) {")
        self.assertIn('if (g.n_mtp == 0) {', body)
        self.assertIn('ignored: no drafter (no DSpark blocks loaded)', body)
        self.assertIn("return true;", body)
        # the note comes before the parsing (the key is inert with no blocks whatever its value)
        self.assertLess(body.index("if (g.n_mtp == 0) {"), body.index("std::vector<long> n;"))
        self.assertNotIn("no DSpark blocks loaded (--dspark none)", body)   # (the old load failure, gone)

    def test_draft_devs_ignores_without_blocks(self):
        body = _method("    bool draft_devs(std::string& err) {")
        self.assertIn('if (g.n_mtp == 0) {', body)
        self.assertIn('ignored: no drafter (no DSpark blocks loaded)', body)
        self.assertIn("return true;", body)
        self.assertLess(body.index("if (g.n_mtp == 0) {"), body.index("const Group& G = groups["))
        self.assertNotIn("no DSpark blocks loaded (--dspark none)", body)   # (the old load failure, gone)

    def test_draft_gpus_still_fails_without_blocks(self):
        """SAGUARO_DS4_DRAFT_GPU is not the plan's (it names DRAFT_VRAM and DRAFT_DEV): it moves the blocks, and
        without them it still refuses - its own wording, its own failure."""
        body = _method("    bool draft_gpus(std::string& err) {")
        self.assertIn("DS4_DRAFT_GPU requires loaded DSpark blocks", body)
        self.assertIn("return false;", body)


if __name__ == "__main__":
    unittest.main()